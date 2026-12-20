"""Strict exchange records for an untrusted visual response and an attributed cue card."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from andaaz.contracts import Record
from andaaz.v1 import Amount, Category, CueId, FrameId, Reason, Time, offsets

type Visibility = Literal["CLEAR", "PARTIAL", "UNCLEAR"]
type Gesture = Literal["NONE", "POSSIBLE", "CLEAR"]
type Violation = Literal[
    "V01",
    "V02",
    "V03",
    "V04",
    "V05",
    "V06",
    "V07",
    "V08",
    "V09",
    "V10",
    "V11",
    "V12",
    "V13",
    "V14",
    "V15",
]
type Statement = Annotated[str, Field(min_length=1, max_length=200, pattern=r"\S")]
type Explanation = Annotated[str, Field(min_length=1, max_length=240, pattern=r"\S")]


class AlignmentResult(Record):
    cue_id: CueId
    selected_frame_id: FrameId | None
    observable_state: Statement | None
    visibility: Visibility
    gesture_shown: Gesture
    reason: Explanation

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if (self.selected_frame_id is None) != (self.visibility == "UNCLEAR") or (
            self.selected_frame_id is None
            and (self.observable_state is not None or self.gesture_shown != "NONE")
        ):
            raise ValueError("inconsistent abstention")
        return self


class EvidenceRef(Record):
    type: Literal["TRANSCRIPT_SPAN", "FRAME", "CORRECTION"]
    id: str = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def valid(self) -> Self:
        if self.type == "TRANSCRIPT_SPAN":
            offsets(self.id)
        return self


class Unknown(Record):
    reason: Reason
    detail: Statement


class Provider(Record):
    id: Literal["bedrock-converse", "strands-bedrock", "local-vlm"]
    model_id: Statement
    prompt_version: Statement
    tokens_in: int | None = Field(ge=0)
    tokens_out: int | None = Field(ge=0)
    latency_ms: int = Field(ge=0)


class MachineText(Record):
    text: str = Field(min_length=1, max_length=1000, pattern=r"\S")
    provenance: Literal["MACHINE"]
    model_id: Statement


class Validation(Record):
    passed: bool
    failures: tuple[Violation, ...]

    @model_validator(mode="after")
    def valid(self) -> Self:
        if self.passed == bool(self.failures) or len(set(self.failures)) != len(self.failures):
            raise ValueError("contradictory validation")
        return self


class CueCard(Record):
    cue_id: CueId
    order: int = Field(ge=1, le=12)
    category: Category
    original_quote: str = Field(min_length=1, max_length=6000, pattern=r"\S")
    transcript_source: Literal["HUMAN", "ASR"]
    language: Annotated[str, Field(min_length=1, max_length=16)] | None
    start_ms: Time
    end_ms: Time
    instruction_text: str = Field(min_length=1, max_length=6500, pattern=r"\S")
    translation: MachineText | None
    support: Literal["STATED", "SHOWN", "BOTH", "UNKNOWN"]
    selected_frame_id: FrameId | None
    observable_state: Statement | None
    visibility: Visibility | None
    gesture_shown: Gesture | None
    candidate_frame_ids: tuple[FrameId, ...] = Field(max_length=6)
    unknowns: tuple[Unknown, ...] = Field(max_length=12)
    explicit_amounts: tuple[Amount, ...] = Field(max_length=16)
    review_state: Literal["NONE", "USER_CONFIRMED", "LEFT_UNKNOWN"]
    evidence_refs: tuple[EvidenceRef, ...] = Field(min_length=1, max_length=3017)
    provider: Provider | None
    validation: Validation
    selected_timestamp_ms: Time | None
    selection_reason: Explanation | None

    @model_validator(mode="after")
    def linked(self) -> Self:
        if self.cue_id != f"c{self.order:02d}" or self.start_ms >= self.end_ms:
            raise ValueError("invalid card position")
        if len(set(self.evidence_refs)) != len(self.evidence_refs):
            raise ValueError("duplicate reference")
        spans = {r.id for r in self.evidence_refs if r.type == "TRANSCRIPT_SPAN"}
        frames = [r.id for r in self.evidence_refs if r.type == "FRAME"]
        corrections = {r.id for r in self.evidence_refs if r.type == "CORRECTION"}
        if not spans or any(
            f != f"{self.cue_id}-f{n:02d}" for n, f in enumerate(self.candidate_frame_ids, 1)
        ):
            raise ValueError("missing speech or foreign frames")
        if self.selected_frame_id is None:
            if (
                frames
                or self.selected_timestamp_ms is not None
                or self.observable_state is not None
                or self.gesture_shown not in ("NONE", None)
                or self.visibility not in ("UNCLEAR", None)
                or self.support in ("BOTH", "SHOWN")
            ):
                raise ValueError("unsupported image claim")
        elif (
            self.selected_frame_id not in self.candidate_frame_ids
            or frames != [self.selected_frame_id]
            or self.selected_timestamp_ms is None
            or self.provider is None
            or self.selection_reason is None
            or self.visibility not in ("CLEAR", "PARTIAL")
            or self.gesture_shown is None
            or not self.validation.passed
        ):
            raise ValueError("missing image binding")
        if self.support == "UNKNOWN" and not self.unknowns:
            raise ValueError("missing reason")
        if any(u.reason == "ASR_UNCLEAR" for u in self.unknowns) and any(
            a.source_type == "STATED" for a in self.explicit_amounts
        ):
            raise ValueError("uncertain measurement")
        confirmed = set[str]()
        for amount in self.explicit_amounts:
            if amount.source_type == "STATED":
                if amount.source_span_id not in spans:
                    raise ValueError("unsupported stated amount")
            else:
                confirmed.add(str(amount.correction_id))
        if confirmed != corrections or bool(confirmed) != (self.review_state == "USER_CONFIRMED"):
            raise ValueError("unverified correction")
        return self
