"""Offline v1 interchange checks. Parsing grants no permission to use a recording."""

import json
import re
from itertools import pairwise
from typing import Annotated, Literal, Never, Self
from uuid import UUID

from pydantic import UUID4, BaseModel, Field, model_validator

from andaaz.alignment import unique_fields
from andaaz.contracts import Digest, Record

LIMIT = 4 * 1024 * 1024
Time = Annotated[int, Field(ge=0, le=180_000)]
Name = Annotated[str, Field(max_length=80, pattern=r"\S")]
Category = Literal[
    "DEICTIC_QUANTITY", "DEICTIC_STATE", "STATE", "EXPLICIT_QUANTITY", "TIMING", "SOUND_SMELL"
]
Reason = Literal[
    "NOT_STATED",
    "AMBIGUOUS_GESTURE",
    "ASR_UNCLEAR",
    "NOT_VISIBLE",
    "UNRESOLVED_UNIT",
    "UNRESOLVED_ASSOCIATION",
    "ALIGNMENT_FAILED",
    "VALIDATION_FAILED",
]


class Translation(Record):
    text: str = Field(min_length=1, max_length=1000, pattern=r"\S")
    provenance: Literal["MACHINE"]


class ReferenceAmount(Record):
    ingredient: str = Field(min_length=1, max_length=100, pattern=r"\S")
    value: str = Field(
        min_length=1, max_length=30, pattern=r"^(0|[1-9][0-9]{0,5})([.][0-9]{1,6})?$"
    )
    unit: str = Field(min_length=1, max_length=30, pattern=r"\S")

    @model_validator(mode="after")
    def positive(self) -> Self:
        if not self.value.strip("0."):
            raise ValueError("reference quantity must be positive")
        return self


class Label(Record):
    label_id: Name
    category: Category
    quote_text: str = Field(min_length=1, max_length=6000, pattern=r"\S")
    quote_start_ms: Time
    quote_end_ms: Time
    target_intervals: tuple[tuple[Time, Time], ...] = Field(max_length=10)
    alignable: bool
    visibility: Literal["CLEAR", "PARTIAL", "NONE"]
    explicit_amounts: tuple[ReferenceAmount, ...] = Field(max_length=16)
    expected_unknown: tuple[Reason, ...] = Field(max_length=8)
    needs_visual: bool
    notes: str = Field(max_length=1000)
    annotator: Name

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if self.quote_start_ms >= self.quote_end_ms:
            raise ValueError("empty or reversed quote")
        if (
            self.alignable != bool(self.target_intervals)
            or self.alignable != (self.visibility != "NONE")
            or (self.alignable and not self.needs_visual)
        ):
            raise ValueError("visual targets conflict with label")
        if self.target_intervals != tuple(sorted(self.target_intervals)) or any(
            start >= stop for start, stop in self.target_intervals
        ):
            raise ValueError("invalid target interval order")
        return self


class Labels(Record):
    schema_version: Literal["1.0"]
    clip_id: Name
    clip_sha256: Digest
    duration_ms: Time
    role: Literal["DEVELOPMENT", "HELD_OUT"]
    guideline_version: str = Field(min_length=1, max_length=20, pattern=r"\S")
    labels: tuple[Label, ...] = Field(max_length=100)

    @model_validator(mode="after")
    def bounded(self) -> Self:
        if len({label.label_id for label in self.labels}) != len(self.labels):
            raise ValueError("duplicate label")
        last = -1
        for row in self.labels:
            if (
                row.quote_start_ms < last
                or row.quote_end_ms > self.duration_ms
                or any(stop > self.duration_ms for _, stop in row.target_intervals)
            ):
                raise ValueError("labels unordered or outside excerpt")
            last = row.quote_start_ms
        return self

    def verify(self, *, clip: str, duration_ms: int, role: str) -> None:
        """Check the expected identity supplied independently of the annotation."""
        if (clip, duration_ms, role) != (self.clip_sha256, self.duration_ms, self.role):
            raise ValueError("annotation identity mismatch")


class Word(Record):
    text: str = Field(min_length=1, max_length=200, pattern=r"\S")
    start_ms: Time
    end_ms: Time
    char_start: int = Field(ge=0, lt=6000)
    char_end: int = Field(ge=1, le=6000)


class Segment(Record):
    segment_id: str = Field(pattern="^[A-Za-z0-9_-]{1,80}$")
    start_ms: Time
    end_ms: Time
    text: str = Field(min_length=1, max_length=6000, pattern=r"\S")
    words: tuple[Word, ...] = Field(max_length=1000)
    avg_logprob: float | None = Field(allow_inf_nan=False)
    no_speech_prob: float | None = Field(ge=0, le=1)

    @model_validator(mode="after")
    def indexed(self) -> Self:
        if self.start_ms >= self.end_ms:
            raise ValueError("empty segment")
        pos, end = 0, self.start_ms
        for w in self.words:
            if not (
                end <= w.start_ms < w.end_ms <= self.end_ms
                and pos <= w.char_start < w.char_end <= len(self.text)
                and self.text[w.char_start : w.char_end] == w.text
            ):
                raise ValueError("unbound word")
            pos, end = w.char_end, w.end_ms
        return self

    def uncertain(self) -> bool:
        return (
            self.avg_logprob is None
            or self.no_speech_prob is None
            or self.avg_logprob < -1
            or self.no_speech_prob > 0.6
        )


def offsets(span: str) -> tuple[str, int, int]:
    match = re.fullmatch(r"([A-Za-z0-9_-]{1,80}):([0-9]{1,4})-([0-9]{1,4})", span)
    if not match or not 0 <= int(match[2]) < int(match[3]) <= 6000:
        raise ValueError("invalid speech reference")
    return match[1], int(match[2]), int(match[3])


ModelName = Annotated[str, Field(min_length=1, max_length=200, pattern=r"\S")]


class Transcript(Record):
    schema_version: Literal["1.0"]
    source: Literal["ASR", "HUMAN"]
    proxy_sha256: Digest
    duration_ms: Time
    language: str = Field(min_length=1, max_length=16, pattern=r"\S")
    model_id: ModelName | None
    model_revision: ModelName | None
    compute_type: Annotated[str, Field(min_length=1, max_length=30, pattern=r"\S")] | None
    runtime_ms: int = Field(ge=0)
    segments: tuple[Segment, ...] = Field(max_length=500)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if any(
            (value is None) != (self.source == "HUMAN")
            for value in (self.model_id, self.model_revision, self.compute_type)
        ):
            raise ValueError("inconsistent transcript provenance")
        if len({s.segment_id for s in self.segments}) != len(self.segments):
            raise ValueError("duplicate segment")
        end = 0
        for s in self.segments:
            if not end <= s.start_ms < s.end_ms <= self.duration_ms:
                raise ValueError("invalid segment timeline")
            if self.source == "HUMAN" and (
                s.avg_logprob is not None or s.no_speech_prob is not None
            ):
                raise ValueError("model scores on human transcription")
            end = s.end_ms
        return self

    def span(self, span: str) -> str:
        name, start, stop = offsets(span)
        for s in self.segments:
            if name == s.segment_id and stop <= len(s.text):
                return s.text[start:stop]
        raise ValueError("out-of-bounds speech reference")


class Amount(ReferenceAmount):
    unit_status: Literal["KNOWN"]
    source_type: Literal["STATED", "USER_CONFIRMED"]
    source_span_id: str | None
    correction_id: UUID | None

    @model_validator(mode="after")
    def attributed(self) -> Self:
        if self.source_type == "STATED":
            if self.source_span_id is None or self.correction_id is not None:
                raise ValueError("expected speech source")
            offsets(self.source_span_id)
        elif self.source_span_id is not None or self.correction_id is None:
            raise ValueError("expected correction source")
        return self


JobId = Annotated[str, Field(pattern="^j[a-f0-9]{32}$")]
CueId = Annotated[str, Field(pattern=r"^c(0[1-9]|1[0-2])$")]
FrameId = Annotated[str, Field(pattern=r"^c(0[1-9]|1[0-2])-f0[1-6]$")]
VISUAL = ("DEICTIC_QUANTITY", "DEICTIC_STATE", "STATE")


class Frame(Record):
    frame_id: FrameId
    timestamp_ms: Time
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    blur_score: float = Field(ge=0, allow_inf_nan=False)
    luminance: float = Field(ge=0, le=255)
    sha256: Digest
    storage_key: str = Field(min_length=1, max_length=500)
    visibility_hint: Literal["OK", "LOW", "DARK"]
    model_sha256: Digest
    proxy_sha256: Digest
    display_asset_id: str = Field(min_length=1, max_length=100)


class CueCandidate(Record):
    cue_id: CueId
    order: int = Field(ge=1, le=12)
    category: Category
    needs_visual: bool
    original_quote: str = Field(min_length=1, max_length=6000, pattern=r"\S")
    span_ids: tuple[str, ...] = Field(min_length=1, max_length=3000)
    start_ms: Time
    end_ms: Time
    window_start_ms: Time
    window_end_ms: Time
    time_precision: Literal["WORD", "SEGMENT"]
    asr_low_confidence: bool
    explicit_amounts: tuple[Amount, ...] = Field(max_length=16)
    candidate_frames: tuple[Frame, ...] = Field(max_length=6)
    detector_version: str = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def grounded(self) -> Self:
        if (
            self.cue_id != f"c{self.order:02d}"
            or self.needs_visual != (self.category in VISUAL)
            or self.start_ms >= self.end_ms
            or not 0 < self.window_end_ms - self.window_start_ms <= 15000
            or self.window_start_ms >= self.end_ms
            or self.window_end_ms <= self.start_ms
        ):
            raise ValueError("invalid cue position")
        ranges = [offsets(span) for span in self.span_ids]
        if any(a[0] != b[0] or a[2] > b[1] for a, b in pairwise(ranges)):
            raise ValueError("ambiguous speech spans")
        if any(
            a.source_type != "STATED" or a.source_span_id not in self.span_ids
            for a in self.explicit_amounts
        ) or (self.asr_low_confidence and self.explicit_amounts):
            raise ValueError("unsupported amount")
        if self.category == "EXPLICIT_QUANTITY" and not self.explicit_amounts:
            raise ValueError("missing amount")
        last = -1
        for n, f in enumerate(self.candidate_frames, 1):
            if (
                not self.needs_visual
                or f.frame_id != f"{self.cue_id}-f{n:02d}"
                or not self.window_start_ms <= f.timestamp_ms <= self.window_end_ms
                or f.timestamp_ms <= last
            ):
                raise ValueError("invalid frame position")
            last = f.timestamp_ms
        return self


class Candidates(Record):
    schema_version: Literal["1.0"]
    job_id: JobId
    run_id: UUID4
    proxy_sha256: Digest
    truncated_cues: int = Field(ge=0)
    cues: tuple[CueCandidate, ...] = Field(max_length=12)

    @model_validator(mode="after")
    def ordered(self) -> Self:
        last = -1
        for n, c in enumerate(self.cues, 1):
            if (
                c.order != n
                or c.start_ms < last
                or any(f.proxy_sha256 != self.proxy_sha256 for f in c.candidate_frames)
            ):
                raise ValueError("invalid cue sequence or proxy")
            last = c.start_ms
        return self


MODELS: dict[str, type[Record]] = {
    "labels": Labels,
    "translation_result": Translation,
    "transcript": Transcript,
    "amount": Amount,
    "cue_candidate": CueCandidate,
    "candidates": Candidates,
}


def _reject(_: str) -> Never:
    raise ValueError("non-finite JSON")


def parse(kind: str, raw: bytes) -> BaseModel:
    """Validate one document, rejecting ambiguous input before typed decoding."""
    from andaaz.v1_arrays import Baseline, Proposals
    from andaaz.v1_cards import AlignmentResult, CueCard
    from andaaz.v1_evaluation import Summary
    from andaaz.v1_public import PublicIndex, PublicRecipe
    from andaaz.v1_review import Correction, ReviewRequest
    from andaaz.v1_run import MODELS as runs

    models: dict[str, type[BaseModel]] = {
        "baseline_text": Baseline,
        "cue_proposal": Proposals,
        "eval_summary": Summary,
        "public_index": PublicIndex,
        "public_recipe": PublicRecipe,
        **MODELS,
        **runs,
        "alignment_result": AlignmentResult,
        "cue_card": CueCard,
        "review_request": ReviewRequest,
        "correction": Correction,
    }
    if kind not in models or len(raw) > LIMIT:
        raise ValueError("unsupported contract or input too large")
    try:
        json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields, parse_constant=_reject)
        return models[kind].model_validate_json(raw)
    except (ValueError, RecursionError):
        # A validation error can include raw bytes, transcript or identity.
        raise ValueError("invalid v1 document") from None
