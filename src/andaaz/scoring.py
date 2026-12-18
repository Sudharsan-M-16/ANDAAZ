"""Predeclared utterance matching and timestamp evaluation. No inference here."""

import re
from collections import Counter
from statistics import median
from typing import Literal, Self

from pydantic import Field, model_validator

from andaaz.cache import fingerprint
from andaaz.contracts import Abstain, Digest, Millis, Record, ShortText, Spoken, Unavailable, Visual
from andaaz.evidence import Result, amounts

SLACK = 2000


class Annotation(Record):
    quote: str = Field(max_length=500, pattern=r"\S")
    start: Millis
    end: Millis
    visible: Literal["clear", "partial", "none", "speech"]
    targets: tuple[tuple[Millis, Millis], ...] = Field(max_length=10)
    measures: tuple[ShortText, ...] = Field(max_length=10)
    unknown: bool

    @model_validator(mode="after")
    def check(self) -> Self:
        if self.start >= self.end or any(left >= right for left, right in self.targets):
            raise ValueError("invalid annotation time interval")
        if bool(self.targets) != (self.visible in {"clear", "partial"}):
            raise ValueError("visible actions require target intervals")
        if any(m not in self.quote for m in self.measures):
            raise ValueError("reference measure must be quoted")
        return self


class Identity(Record):
    source: Digest
    video: Digest
    start: Millis
    end: Millis


class Sheet(Record):
    manifest: Identity
    origin: Literal["provisional-ai", "human"]
    rows: tuple[Annotation, ...] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def check(self) -> Self:
        length = self.manifest.end - self.manifest.start
        previous = -1
        for row in self.rows:
            if row.start <= previous or row.end > length or any(r > length for _, r in row.targets):
                raise ValueError("annotations out of bounds or repeated")
            previous = row.start
        return self


class Claims(Record):
    count: int = Field(ge=0, le=10)
    unsupported: int = Field(ge=0, le=10)
    not_quoted: int = Field(ge=0, le=10)
    phrases: tuple[Digest, ...]
    missing_amount: bool

    @model_validator(mode="after")
    def check(self) -> Self:
        if not self.not_quoted <= self.unsupported <= self.count == len(self.phrases) or (
            self.count == 0 and not self.missing_amount
        ):
            raise ValueError("inconsistent measure counts")
        return self


def phrase_id(phrase: str) -> str:
    return fingerprint(" ".join(phrase.casefold().split()))


def claims(line: str, phrases: tuple[str, ...]) -> Claims:
    """Count dropped hedges, qualifiers and non-verbatim measures as unsupported."""
    supported = [m.quote for m in amounts(line) if isinstance(m, Spoken)]
    missing = 0
    for word in phrases:
        if word in supported:
            supported.remove(word)
        else:
            missing += 1
    return Claims(
        count=len(phrases),
        unsupported=missing,
        not_quoted=sum(x not in line for x in phrases),
        phrases=tuple(phrase_id(x) for x in phrases),
        missing_amount=not any(
            not re.search(r"\b(minutes?|seconds?|hours?|degrees?)\b", x, re.I) for x in phrases
        ),
    )


class Prediction(Record):
    start: Millis
    end: Millis
    candidates: tuple[Millis, ...]
    selected: Millis | None
    outcome: Literal["visual", "abstain", "unavailable"]
    measured: Claims
    text: Claims | None

    @property
    def nearest(self) -> int:
        return min(self.candidates, key=lambda t: (abs(2 * t - self.start - self.end), t))

    @model_validator(mode="after")
    def check(self) -> Self:
        if (self.selected is not None) != (self.outcome == "visual") or (
            self.selected is not None and self.selected not in self.candidates
        ):
            raise ValueError("invalid selection")
        if not self.candidates or any(not self.start <= t < self.end for t in self.candidates):
            raise ValueError("invalid candidate time")
        return self


def predictions(result: Result, controls: tuple[Claims | None, ...]) -> tuple[Prediction, ...]:
    offset = result.source.start_ms
    outputs: list[Prediction] = []
    for m, text in zip(result.moments, controls, strict=True):
        line = result.transcript.utterances[m.utterance_index]
        answer = m.alignment
        selected = None
        if isinstance(answer, Visual):
            selected = next(f.at_ms for f in m.candidates if f.frame_id == answer.frame_id) - offset
        outputs.append(
            Prediction(
                start=line.start_ms - offset,
                end=line.end_ms - offset,
                candidates=tuple(f.at_ms - offset for f in m.candidates),
                selected=selected,
                outcome="abstain"
                if isinstance(answer, Abstain)
                else ("unavailable" if isinstance(answer, Unavailable) else "visual"),
                measured=claims(
                    line.text, tuple(a.quote for a in m.amounts if isinstance(a, Spoken))
                ),
                text=text,
            )
        )
    return tuple(outputs)


def match(rows: tuple[Annotation, ...], outputs: tuple[Prediction, ...]) -> dict[int, int]:
    edges: list[tuple[int, int, int, int]] = []
    for i, row in enumerate(rows):
        for j, pred in enumerate(outputs):
            delta = abs(row.start - pred.start)
            overlap = max(0, min(row.end, pred.end) - max(row.start, pred.start))
            if overlap or delta <= SLACK:
                edges.append((delta, -overlap, i, j))
    pairs: dict[int, int] = {}
    for _, _, i, j in sorted(edges):
        if i not in pairs and j not in pairs.values():
            pairs[i] = j
    return pairs


def error_ms(at: int, row: Annotation) -> int:
    """Discrete ms distance to a half-open interval. The rightmost valid ms is end-1."""
    return min(max(left - at, at - right + 1, 0) for left, right in row.targets)


class Fraction(Record):
    count: int = Field(ge=0)
    total: int = Field(ge=0)

    @property
    def value(self) -> float | None:
        return self.count / self.total if self.total else None


def ratio(n: int, d: int) -> Fraction:
    if n > d:
        raise ValueError("invalid denominator")
    return Fraction(count=n, total=d)


class System(Record):
    selected: int | None
    timing_hits: Fraction | None
    within_2s: Fraction | None
    precision: Fraction | None
    median_error_ms: float | None
    correct_abstentions: Fraction | None
    abstentions: int | None
    unknown_recovery: Fraction
    unsupported_measures: Fraction
    unquoted_measures: Fraction
    reference_measures: Fraction
    provider_failures: int


class Scores(Record):
    cue_precision: Fraction
    cue_recall: Fraction
    f1: float | None
    missed: int
    unmatched: int
    candidate_recall: Fraction
    candidates_within_2s: Fraction
    text_only: System
    nearest: System
    andaaz: System


def score(rows: tuple[Annotation, ...], outputs: tuple[Prediction, ...]) -> Scores:
    matches = match(rows, outputs)
    visible = [(rows[i], outputs[j]) for i, j in matches.items() if rows[i].targets]
    hidden = sum(not row.targets for row in rows)
    unknown = sum(r.unknown for r in rows)

    def candidates(slack: int) -> Fraction:
        return ratio(
            sum(any(error_ms(t, r) <= slack for t in p.candidates) for r, p in visible),
            len(visible),
        )

    def system(name: Literal["text", "nearest", "andaaz"]) -> System:
        text = name == "text"
        multimodal = name == "andaaz"
        amounts = [p.text if text else p.measured for p in outputs]
        recovered = sum(
            1
            for i, j in matches.items()
            if rows[i].unknown and (claim := amounts[j]) is not None and claim.missing_amount
        )
        valid = [c for c in amounts if c is not None]
        exact = sum(
            (Counter(map(phrase_id, rows[i].measures)) & Counter(claim.phrases)).total()
            for i, j in matches.items()
            if (claim := amounts[j]) is not None
        )
        selected = [p.selected if multimodal else p.nearest for p in outputs]
        errors = [
            error_ms(at, rows[i])
            for i, j in matches.items()
            if rows[i].targets and (at := selected[j]) is not None
        ]
        total = sum(s is not None for s in selected)
        hits = errors.count(0)
        correct = (
            sum(not rows[i].targets and outputs[j].outcome == "abstain" for i, j in matches.items())
            if multimodal
            else 0
        )
        return System(
            selected=None if text else total,
            timing_hits=None if text else ratio(hits, len(visible)),
            within_2s=None if text else ratio(sum(e <= SLACK for e in errors), len(visible)),
            precision=None if text else ratio(hits, total),
            median_error_ms=median(errors) if not text and errors else None,
            correct_abstentions=None if text else ratio(correct, hidden),
            abstentions=None
            if text
            else (sum(p.outcome == "abstain" for p in outputs) if multimodal else 0),
            unknown_recovery=ratio(recovered, unknown),
            unsupported_measures=ratio(
                sum(c.unsupported for c in valid), sum(c.count for c in valid)
            ),
            unquoted_measures=ratio(sum(c.not_quoted for c in valid), sum(c.count for c in valid)),
            reference_measures=ratio(exact, sum(len(row.measures) for row in rows)),
            provider_failures=(len(amounts) - len(valid))
            if text
            else (sum(p.outcome == "unavailable" for p in outputs) if multimodal else 0),
        )

    n = len(matches)
    return Scores(
        cue_precision=ratio(n, len(outputs)),
        cue_recall=ratio(n, len(rows)),
        f1=2 * n / (len(rows) + len(outputs)) if rows or outputs else None,
        missed=len(rows) - n,
        unmatched=len(outputs) - n,
        candidate_recall=candidates(0),
        candidates_within_2s=candidates(SLACK),
        text_only=system("text"),
        nearest=system("nearest"),
        andaaz=system("andaaz"),
    )
