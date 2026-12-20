"""Validate private exchange records without granting authority or writing a correction."""

import hashlib
import re
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, field_validator, model_validator

from andaaz.contracts import Digest, Record
from andaaz.quantities import INGREDIENTS, UNITS
from andaaz.statements import tokens
from andaaz.v1 import Amount, CueId, JobId, ReferenceAmount, parse
from andaaz.v1_cards import Explanation
from andaaz.v1_run import Count, Label, Result


class ReviewRequest(Record):
    operation: Literal["CONFIRM_AMOUNT", "LEAVE_UNKNOWN"]
    cue_id: CueId
    ingredient: str | None
    value: str | None
    unit: str | None
    reason: Explanation
    expected_revision: Count
    idempotency_key: UUID

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if self.operation == "LEAVE_UNKNOWN":
            if any(part is not None for part in (self.ingredient, self.value, self.unit)):
                raise ValueError("a non-decision carries no value")
        else:
            if self.ingredient is None or self.value is None or self.unit is None:
                raise ValueError("incomplete owner measurement")
            ReferenceAmount(ingredient=self.ingredient, value=self.value, unit=self.unit)
        return self

    def verify(self, result: Result) -> None:
        card = next((c for c in result.recipe.cue_cards if c.cue_id == self.cue_id), None)
        if (
            card is None
            or card.explicit_amounts
            or card.review_state != "NONE"
            or not any(
                item.reason
                in ("NOT_STATED", "UNRESOLVED_UNIT", "UNRESOLVED_ASSOCIATION", "AMBIGUOUS_GESTURE")
                for item in card.unknowns
            )
        ):
            raise ValueError("unknown or resolved target")
        if self.operation == "CONFIRM_AMOUNT":
            mentions = {
                INGREDIENTS[t] for t, _, _ in tokens(card.original_quote) if t in INGREDIENTS
            }
            if self.ingredient not in mentions or self.unit not in UNITS.values():
                raise ValueError("confirm a named ingredient and canonical unit only")


class Correction(Record):
    correction_id: UUID
    job_id: JobId
    run_id: UUID
    result_sha256: Digest
    request: ReviewRequest
    resulting_revision: int = Field(ge=1)
    actor_label: Label
    created_at: AwareDatetime

    @field_validator("created_at", mode="before")
    @classmethod
    def iso_timestamp(cls, value: object) -> object:
        if isinstance(value, str) and not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:[0-9]{2})",
            value,
        ):
            raise ValueError("timestamp requires date, time and zone")
        return datetime.fromisoformat(value) if isinstance(value, str) else value

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if self.resulting_revision != self.request.expected_revision + 1:
            raise ValueError("revision jump")
        return self

    def measurement(self) -> Amount | None:
        r = self.request
        if r.ingredient is None or r.unit is None or r.value is None:
            return None
        return Amount(
            ingredient=r.ingredient,
            value=r.value,
            unit=r.unit,
            unit_status="KNOWN",
            source_type="USER_CONFIRMED",
            source_span_id=None,
            correction_id=self.correction_id,
        )


def audit(original: bytes, history: tuple[Correction, ...]) -> tuple[Correction, ...]:
    """Check the exact serialized result and every revision, deduplicating identical receipts."""
    result = parse("result", original)
    if not isinstance(result, Result):
        raise ValueError("wrong result type")
    sha = hashlib.sha256(original).hexdigest()
    seen: dict[UUID, Correction] = {}
    ids: set[UUID] = set()
    for item in history:
        request = item.request
        key = request.idempotency_key
        if key in seen:
            if item != seen[key]:
                raise ValueError("different owner request under reused key")
            continue
        if (
            item.job_id != result.job_id
            or item.run_id != result.run_id
            or item.result_sha256 != sha
            or request.expected_revision != len(seen)
            or item.correction_id in ids
        ):
            raise ValueError("wrong result, repeated ID or stale revision")
        request.verify(result)
        ids.add(item.correction_id)
        seen[key] = item
    return tuple(seen.values())
