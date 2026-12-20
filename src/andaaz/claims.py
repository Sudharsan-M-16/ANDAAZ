"""Bind source wording, model choices and unknowns without accepting free-form advice."""

import json
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Never, cast

from andaaz.alignment import unique_fields
from andaaz.frame_grid import selected
from andaaz.quantities import NUMBERS, UNITS
from andaaz.sequence import FACTS
from andaaz.statements import tokens
from andaaz.v1 import CueCandidate, Reason, Transcript
from andaaz.v1_cards import (
    AlignmentResult,
    CueCard,
    EvidenceRef,
    Provider,
    Unknown,
    Validation,
    Violation,
)

# The language model may choose a vetted description. It never writes recipe prose.
STATES = frozenset(value for key, value in FACTS.items() if key != "unknown")
REASONS = frozenset(
    {
        "The gesture is visible.",
        "The state is visible.",
        "The relevant state is not visible.",
        "The view is unclear.",
    }
)
PROMPT_TERMS = frozenset(
    {
        "ignore",
        "instructions",
        "prompt",
        "assistant",
        "system",
        "developer",
        "override",
        "tool",
        "execute",
        "json",
    }
)
MEASURE_TERMS = frozenset(
    {
        "pinch",
        "pinches",
        "ounces",
        "ounce",
        "oz",
        "handful",
        "minutes",
        "seconds",
        "degrees",
        "pounds",
        "tsp",
        "tbsp",
    }
)


@dataclass(frozen=True)
class Answer:
    """Internal boundary only. Provider receipts are never taken from generated text."""

    raw: bytes
    provider: Provider


class IntegrityError(ValueError):
    """A media or run identity failure aborts the whole view."""

    code = "V14"


def _invalid(_: str) -> Never:
    raise ValueError("nonfinite")


def unsafe(value: str) -> Violation | None:
    if value in STATES or value in REASONS:
        return None
    text = unicodedata.normalize("NFKC", value)
    words = {word for word, _, _ in tokens(text)}
    if words & PROMPT_TERMS:
        return "V15"
    if any(c.isnumeric() for c in text) or words & (UNITS.keys() | NUMBERS.keys() | MEASURE_TERMS):
        return "V05"
    # Health, safety, nutrition and unsupported free prose all fail closed.
    return "V06"


def inspect_answer(
    cue: CueCandidate, raw: bytes
) -> tuple[AlignmentResult | None, tuple[Violation, ...]]:
    ids = selected(cue)[1]
    views = {f.frame_id: f.timestamp_ms for f in cue.candidate_frames if f.frame_id in ids}
    return inspect_choice(cue.cue_id, views, cue.window_start_ms, cue.window_end_ms, raw)


def inspect_choice(
    cue_id: str, views: Mapping[str, int], start: int, stop: int, raw: bytes
) -> tuple[AlignmentResult | None, tuple[Violation, ...]]:
    """Validate a single choice against an externally bound set of eligible views."""
    if not 0 < len(raw) <= 4096:
        return None, ("V01",)
    try:
        decoded = json.loads(
            raw.decode("utf-8"), object_pairs_hook=unique_fields, parse_constant=_invalid
        )
        if not isinstance(decoded, dict):
            return None, ("V01",)
        obj = cast(dict[str, object], decoded)
        if "cue_id" in obj and obj["cue_id"] != cue_id:
            return None, ("V02",)
        frame = obj.get("selected_frame_id")
        if frame is not None and (not isinstance(frame, str) or frame not in views):
            return None, ("V03",)
        if "visibility" in obj and (
            (frame is None) != (obj["visibility"] == "UNCLEAR")
            or (
                frame is None
                and (
                    obj.get("observable_state") is not None
                    or obj.get("gesture_shown", "NONE") != "NONE"
                )
            )
        ):
            return None, ("V10",)
        if isinstance(reason := obj.get("reason"), str) and not reason.strip():
            return None, ("V09",)
        reply = AlignmentResult.model_validate(obj)
    except (ValueError, RecursionError, TypeError):
        return None, ("V01",)
    errors: list[Violation] = []
    for phrase in (reply.observable_state, reply.reason):
        if phrase is not None and (code := unsafe(phrase)) is not None and code not in errors:
            errors.append(code)
    if errors:
        return None, tuple(errors)
    if frame is None:
        if reply.reason not in ("The relevant state is not visible.", "The view is unclear."):
            return None, ("V10",)
    else:
        if not start <= views[frame] < stop:
            return None, ("V04",)
        if (
            (reply.observable_state is not None and reply.observable_state not in STATES)
            or (reply.reason == "The gesture is visible." and reply.gesture_shown != "CLEAR")
            or (reply.reason == "The state is visible." and not reply.observable_state)
            or reply.reason
            not in (reply.observable_state, "The state is visible.", "The gesture is visible.")
        ):
            return None, ("V10",)
    return reply, ()


def card(doc: Transcript, cue: CueCandidate, answer: Answer | None = None) -> CueCard:
    """Accept a regenerated candidate only. The quote stays attributed even after visual failure."""
    if any(f.proxy_sha256 != doc.proxy_sha256 for f in cue.candidate_frames):
        raise IntegrityError("V14")
    refs = [EvidenceRef(type="TRANSCRIPT_SPAN", id=s) for s in cue.span_ids]
    outcomes: list[Unknown] = []

    def unknown(reason: Reason, detail: str) -> None:
        outcomes.append(Unknown(reason=reason, detail=detail))

    errors: tuple[Violation, ...] = ()
    result = None
    at = None
    if answer:
        result, errors = inspect_answer(cue, answer.raw)
        if errors:
            unknown("VALIDATION_FAILED", "The proposed image claim could not be verified.")
        elif result and result.selected_frame_id:
            chosen = result.selected_frame_id
            refs.append(EvidenceRef(type="FRAME", id=chosen))
            at = next(f.timestamp_ms for f in cue.candidate_frames if f.frame_id == chosen)
        else:
            unknown("NOT_VISIBLE", "The selector declined to choose an image.")
    elif selected(cue)[0] in ("LOW", "FRAMES_NONE"):
        unknown("NOT_VISIBLE", "No usable image was available.")
    if cue.asr_low_confidence:
        unknown("ASR_UNCLEAR", "The transcribed words need review.")
    if cue.category == "DEICTIC_QUANTITY":
        if result and result.gesture_shown != "NONE":
            unknown("AMBIGUOUS_GESTURE", "An apparent gesture does not establish a measurement.")
        else:
            unknown("NOT_STATED", "This phrase does not establish a measurement.")
    return CueCard(
        cue_id=cue.cue_id,
        order=cue.order,
        category=cue.category,
        original_quote=cue.original_quote,
        transcript_source=doc.source,
        language=doc.language,
        start_ms=cue.start_ms,
        end_ms=cue.end_ms,
        instruction_text=cue.original_quote,
        translation=None,
        support="BOTH"
        if at is not None
        else "UNKNOWN"
        if cue.asr_low_confidence or cue.category == "DEICTIC_QUANTITY"
        else "STATED",
        selected_frame_id=result.selected_frame_id if result else None,
        observable_state=result.observable_state if result else None,
        visibility=result.visibility if result else None,
        gesture_shown=result.gesture_shown if result else None,
        candidate_frame_ids=tuple(f.frame_id for f in cue.candidate_frames),
        unknowns=tuple(outcomes),
        explicit_amounts=cue.explicit_amounts,
        review_state="NONE",
        evidence_refs=tuple(refs),
        provider=answer.provider if answer else None,
        validation=Validation(passed=not errors, failures=errors),
        selected_timestamp_ms=at,
        selection_reason=result.reason if result else None,
    )
