"""List documents for an isolated text baseline and optional cue proposals."""

from dataclasses import dataclass
from typing import Self
from uuid import UUID

from pydantic import ConfigDict, Field, RootModel, model_validator

from andaaz.contracts import Record
from andaaz.statements import derive
from andaaz.v1 import Candidates, Category, CueId, JobId, ReferenceAmount, Transcript, offsets


class Line(Record):
    cue_id: CueId
    instruction_text: str = Field(min_length=1, max_length=1000, pattern=r"\S")
    amounts: tuple[ReferenceAmount, ...] = Field(max_length=16)
    unknown: bool

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if self.unknown == bool(self.amounts):
            raise ValueError("amounts and unknown flag conflict")
        return self


class Baseline(RootModel[tuple[Line, ...]]):
    model_config = ConfigDict(strict=True, frozen=True)
    root: tuple[Line, ...] = Field(max_length=12)

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if len({r.cue_id for r in self.root}) != len(self.root):
            raise ValueError("duplicate baseline cue")
        return self

    def verify(self, ids: tuple[str, ...]) -> None:
        if tuple(r.cue_id for r in self.root) != ids:
            raise ValueError("baseline cue inventory mismatch")


class Proposal(Record):
    segment_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    char_start: int = Field(ge=0, lt=6000)
    char_end: int = Field(gt=0, le=6000)
    category: Category

    @model_validator(mode="after")
    def bounded(self) -> Self:
        if self.char_start >= self.char_end:
            raise ValueError("empty proposal")
        return self

    def quote(self, source: Transcript) -> str:
        value = source.span(f"{self.segment_id}:{self.char_start}-{self.char_end}")
        if not value.strip():
            raise ValueError("blank proposal")
        return value


@dataclass(frozen=True)
class Pool:
    rules: Candidates
    extra: tuple[Proposal, ...]
    omitted: int


class Proposals(RootModel[tuple[Proposal, ...]]):
    model_config = ConfigDict(strict=True, frozen=True)
    root: tuple[Proposal, ...] = Field(max_length=12)

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if len(set(self.root)) != len(self.root):
            raise ValueError("duplicate proposal")
        return self

    def merge(self, source: Transcript, job: JobId, run: UUID) -> Pool:
        """Retain every rule cue unchanged. New spans are untrusted review locations only."""
        rules = derive(source, job, run, draft=source.source == "ASR")
        order = {s.segment_id: i for i, s in enumerate(source.segments)}
        for item in self.root:
            item.quote(source)
        occupied = [offsets(span) for c in rules.cues for span in c.span_ids]
        added: list[Proposal] = []
        for item in sorted(
            self.root, key=lambda p: (order[p.segment_id], p.char_start, -p.char_end, p.category)
        ):
            if len(added) + len(rules.cues) == 12:
                break
            if item.category == "EXPLICIT_QUANTITY" or any(
                item.segment_id == s and a < item.char_end and b > item.char_start
                for s, a, b in occupied
            ):
                continue
            added.append(item)
            occupied.append((item.segment_id, item.char_start, item.char_end))
        return Pool(rules, tuple(added), len(self.root) - len(added))
