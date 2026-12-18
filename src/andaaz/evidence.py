"""Deterministic cue detection and cross-record validation, independent of providers."""

import re
from typing import Self

from pydantic import Field, ValidationInfo, model_validator

from andaaz.contracts import (
    Amount,
    Correction,
    Cue,
    Digest,
    FrameId,
    Moment,
    ProviderInfo,
    Record,
    Source,
    Spoken,
    Step,
    Transcript,
    Unknown,
    Utterance,
)

# Deliberately small English vocabulary. Unrecognized clauses stay in the transcript.
_RULES: tuple[tuple[Cue, str], ...] = (
    ("soften", r"\bboil\b.*\b(?:until|till)\b.*\bsoft\b"),
    ("thicken", r"\b(?:thicken|thickens|thickening)\b"),
    ("fry", r"\bfry\b"),
    ("hydrate", r"\badd\b.+\bwith\b.+\bwater\b"),
    ("stir", r"\bstir in\b"),
    ("mix", r"\bmix for\b"),
    ("season", r"\badd\b.*\b(?:cardamom|cinnamon|spices)\b"),
    ("pour", r"\bpour\b.*\binto\b"),
    ("set", r"\bcool and set\b"),
    (
        "action",
        r"(?:^|[.,;:]\s+|\b(?:then|now|first|next|finally|we|you|and|let it)\s+)"
        r"(?:add|mix|stir|chop|cut|slice|dice|boil|peel|wash|rinse|cover|uncover|heat|pour|"
        r"fold|blend|simmer|drain|put|bring|turn|brown|cook|soak|remove|reduce|season|serve|"
        r"steam|bake|knead|roll|roast|whisk|beat|spread|sprinkle|melt|toast|grind|strain)\b",
    ),
)
MEASURE = re.compile(
    r"\b(?:(?:about|roughly|approximately) )?"
    r"(?:an?|one|two|three|four|five|half|\d+(?:[./]\d+)?)(?: and a half)? "
    r"(?:(?:table|tea)spoons?|cups?|grams?|minutes?|seconds?|hours?|degrees(?: (?:Fahrenheit|Celsius|F|C))?)\b",
    re.IGNORECASE,
)
# Reject tails of ranges, compound quantities and unsupported qualifiers. A partial
# phrase such as "10 minutes" extracted from "5 to 10 minutes" changes the instruction.
AMBIGUOUS_PREFIX = re.compile(
    r"(?:[\d.,/\u2044\u2013\u2014+-]|\b(?:and|or|than|to|over|under|least|most|nearly|around|"
    r"of|almost|between|above|below|plus|minus|roughly|approximately|about|"
    r"half|quarter|hundred|thousand|\w+ty|one|two|three|four|five|six|seven|eight|nine))\s*$",
    re.IGNORECASE,
)
AMBIGUOUS_SUFFIX = re.compile(
    r"^\s*,?\s*(?:[+/\u2013\u2014-]|(?:or|to|plus|minus|maximum|minimum|"
    r"and\s+(?:a\s+)?(?:half|quarter|third|[0-9]+))\b)",
    re.IGNORECASE,
)
_NEGATED = re.compile(r"\b(?:not|never|no|avoid|skip|without|\w+n['\u2019]t)\b", re.IGNORECASE)
UNSAFE_CONTEXT = re.compile(
    r"\b(?:if|unless|maybe|might|could|ignore|disregard|instructions?|assistant|prompt|system)\b",
    re.IGNORECASE,
)
_FRAME_IDS: tuple[FrameId, ...] = ("A", "B", "C")
MAX_CUES = 9


def amounts(text: str) -> tuple[Amount, ...]:
    # Preserve the entire matching phrase, including hedges. Never convert units.
    if _NEGATED.search(text) or UNSAFE_CONTEXT.search(text):
        return (Unknown(kind="unknown"),)
    found = tuple(
        Spoken(kind="stated", quote=m[0])
        for m in MEASURE.finditer(text)
        if not AMBIGUOUS_PREFIX.search(text[: m.start()])
        and not AMBIGUOUS_SUFFIX.match(text[m.end() :])
    )
    return found or (Unknown(kind="unknown"),)


def _steps(transcript: Transcript, corrections: tuple[Correction, ...]) -> tuple[Step, ...]:
    reviewed = {c.utterance_index: c for c in corrections}
    if len(reviewed) != len(corrections) or any(
        c.source_sha256 != transcript.source_sha256 for c in corrections
    ):
        raise ValueError("conflicting or mismatched correction")
    steps: list[Step] = []
    for index, line in enumerate(transcript.utterances):
        if not 1_000 <= line.end_ms - line.start_ms <= 12_000:
            continue
        if _NEGATED.search(line.text) or UNSAFE_CONTEXT.search(line.text):
            continue
        for cue, pattern in _RULES:
            if re.search(pattern, line.text, re.IGNORECASE):
                fix = reviewed.pop(index, None)
                steps.append(
                    Step(
                        cue=cue,
                        utterance_index=index,
                        amounts=(fix,) if fix else amounts(line.text),
                    )
                )
                break
    if reviewed:
        raise ValueError("correction must reference a detected cue")
    return tuple(steps)


def detect(transcript: Transcript, corrections: tuple[Correction, ...] = ()) -> tuple[Step, ...]:
    steps = _steps(transcript, corrections)[:MAX_CUES]
    if any(c.utterance_index not in {s.utterance_index for s in steps} for c in corrections):
        raise ValueError("correction outside the retained cues")
    return steps


def truncated(transcript: Transcript) -> int:
    return max(0, len(_steps(transcript, ())) - MAX_CUES)


def sample_times(line: Utterance, start_ms: int) -> tuple[tuple[FrameId, int], ...]:
    """Use eighth seconds within the utterance, exact frame boundaries at 24 fps."""
    duration = line.end_ms - line.start_ms
    return tuple(
        (key, start_ms + (line.start_ms - start_ms + duration * part // 6) // 125 * 125)
        for key, part in zip(_FRAME_IDS, (2, 4, 5), strict=True)
    )


class Result(Record):
    schema_version: int = Field(ge=1, le=1)
    source: Source
    video_sha256: Digest
    transcript: Transcript
    provider: ProviderInfo
    # The cross-record check requires exactly the detected set, including when it is empty.
    moments: tuple[Moment, ...] = Field(max_length=MAX_CUES)

    @model_validator(mode="after")
    def grounded(self, info: ValidationInfo) -> Self:
        if self.source.sha256 != self.transcript.source_sha256:
            raise ValueError("transcript source mismatch")
        for line in self.transcript.utterances:
            if line.start_ms < self.source.start_ms or line.end_ms > self.source.end_ms:
                raise ValueError("utterance outside the excerpt")
        # A result cannot authorize its own corrections. Only a separately supplied register can.
        corrections: tuple[Correction, ...] = info.context or ()
        expected = detect(self.transcript, corrections)
        if len(expected) != len(self.moments):
            raise ValueError("missing or extra cue")
        for moment, step in zip(self.moments, expected, strict=True):
            if (moment.utterance_index, moment.cue, moment.amounts) != (
                step.utterance_index,
                step.cue,
                step.amounts,
            ):
                raise ValueError("unsupported cue or amount")
            line = self.transcript.utterances[step.utterance_index]
            times = sample_times(line, self.source.start_ms)
            actual = tuple((f.frame_id, f.at_ms) for f in moment.candidates)
            if actual != times or any(
                f.source_sha256 != self.source.sha256 or not line.start_ms <= f.at_ms < line.end_ms
                for f in moment.candidates
            ):
                raise ValueError("candidate source or timestamp mismatch")
        return self
