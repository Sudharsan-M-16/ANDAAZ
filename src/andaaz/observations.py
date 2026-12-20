"""Private owner observations use one unchanged set of timed action candidates."""

from itertools import pairwise
from typing import Literal, Self

from pydantic import Field, model_validator

from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Millis, Record
from andaaz.operations import Index, Operation
from andaaz.sequence import Feature


def subject(proxy: Digest, speech: Digest, op: Operation) -> Digest:
    return fingerprint("owner-views-1", proxy, speech, op.model_dump())


class FrameNote(Record):
    at_ms: Millis
    detail: Feature

    @model_validator(mode="after")
    def on_grid(self) -> Self:
        if self.at_ms % 125:
            raise ValueError("unverified frame time")
        return self


class Observation(Record):
    operation: Literal["OBSERVE"]
    line: int = Field(ge=1, le=200)
    word: int = Field(ge=0, lt=100_000)
    subject: Digest
    frames: tuple[FrameNote, ...] = Field(max_length=3)
    missing: Literal["off_camera", "occluded", "inconclusive"] | None

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if (
            (self.missing is None) != bool(self.frames)
            or len(self.frames) == 1
            or any(left.at_ms >= right.at_ms for left, right in pairwise(self.frames))
        ):
            raise ValueError("expected ordered comparison or explicit absence")
        return self

    def verify(self, speech: Digest, index: Index) -> None:
        op = next((item for item in index.items if item.event.word == self.word), None)
        if (
            not op
            or op.event.line + 1 != self.line
            or self.subject != subject(index.proxy_sha256, speech, op)
            or any(f.at_ms not in op.window.times for f in self.frames)
        ):
            raise ValueError("mismatched speech, operation or picture")


class Recommendation(Record):
    """Render only the current observation and its revision, never a private reason."""

    choice: Observation
    revision: int = Field(ge=1, le=256)
    checksum: Digest
    seal: Digest

    @classmethod
    def create(cls, choice: Observation, revision: int, checksum: Digest) -> Self:
        return cls(
            choice=choice,
            revision=revision,
            checksum=checksum,
            seal=fingerprint("owner-pairing-1", choice.model_dump(), revision, checksum),
        )

    @model_validator(mode="after")
    def bound(self) -> Self:
        if self.seal != fingerprint(
            "owner-pairing-1", self.choice.model_dump(), self.revision, self.checksum
        ):
            raise ValueError("invalid observation seal")
        return self
