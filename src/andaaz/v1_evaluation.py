"""Preserve the denominators, provenance and unmeasured values in a private v1 report."""

from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from andaaz.contracts import Digest, Record
from andaaz.v1_cards import Statement
from andaaz.v1_run import Label

# Denominators must survive a JSON round trip in the reader without loss.
type Count = Annotated[int, Field(ge=0, le=2**53 - 1)]


class Metric(Record):
    name: Label
    numerator: Count | None
    denominator: Count | None
    value: float | None = Field(ge=0, allow_inf_nan=False)
    unit: Literal["ratio", "ms", "count", "microusd"]
    notes: str = Field(max_length=1000)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        n, d, value = self.numerator, self.denominator, self.value
        if (n is None) != (d is None):
            raise ValueError("incomplete fraction")
        if n is not None and d is not None:
            if d == 0:
                if n or value is not None:
                    raise ValueError("no eligible observations")
            elif value != n / d:
                raise ValueError("wrong value for counts")
        elif self.unit == "ratio" and value is not None:
            raise ValueError("a ratio requires supporting counts")
        if (
            self.unit in ("count", "microusd")
            and value is not None
            and (not value.is_integer() or value > 2**53 - 1)
        ):
            raise ValueError("expected whole units")
        return self


class System(Record):
    system: Literal["andaaz", "baseline_text", "baseline_nearest"]
    run_ids: tuple[UUID, ...] = Field(max_length=25)
    model_id: Statement | None
    metrics: tuple[Metric, ...] = Field(max_length=100)

    @model_validator(mode="after")
    def unique(self) -> Self:
        if len(set(self.run_ids)) != len(self.run_ids) or len(
            {m.name for m in self.metrics}
        ) != len(self.metrics):
            raise ValueError("duplicate run or metric")
        return self


class Summary(Record):
    schema_version: Literal["1.0"]
    freeze_hash: Digest
    dataset_version: Label
    git_sha: str = Field(pattern=r"^[a-f0-9]{7,40}$")
    config_hash: Digest
    systems: tuple[System, ...] = Field(max_length=3)
    limitations: tuple[str, ...] = Field(max_length=30)

    @model_validator(mode="after")
    def unique(self) -> Self:
        if len({s.system for s in self.systems}) != len(self.systems) or any(
            not text.strip() or len(text) > 1000 for text in self.limitations
        ):
            raise ValueError("duplicate system or invalid limitation")
        return self

    def verify(self, freeze_hash: Digest, config_hash: Digest) -> None:
        if self.freeze_hash != freeze_hash or self.config_hash != config_hash:
            raise ValueError("changed evaluation input")
