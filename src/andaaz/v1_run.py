"""Strict run interchange. A well-formed record alone never grants permission or proves a claim."""

import hashlib
import re
from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import UUID4, AwareDatetime, Field, field_validator, model_validator

from andaaz.contracts import Digest, Record
from andaaz.v1 import Amount, CueId, JobId, Time
from andaaz.v1_cards import CueCard, Statement

type Label = Annotated[str, Field(min_length=1, max_length=100, pattern=r"\S")]
type Title = Annotated[str, Field(min_length=1, max_length=120, pattern=r"\S")]
type Count = Annotated[int, Field(ge=0)]
type Phase = Literal[
    "CREATED",
    "MEDIA_READY",
    "ASR_READY",
    "CUES_READY",
    "UPLOADED",
    "ALIGNING",
    "VALIDATING",
    "READY",
    "FAILED",
    "CANCELLED",
    "DELETING",
    "DELETED",
]


class Consent(Record):
    consent_ref: Label
    adult_confirmed: bool
    local_processing: bool
    cloud_processing: bool
    cloud_region: Label | None
    cloud_provider: Statement | None
    public_site: bool
    competition_video: bool
    face_allowed: bool
    voice_allowed: bool
    approved_asset_sha256: tuple[Digest, ...] = Field(max_length=150)
    recorded_at: AwareDatetime
    withdrawn: bool

    @field_validator("recorded_at", mode="before")
    @classmethod
    def timestamp(cls, value: object) -> object:
        if isinstance(value, str) and not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)", value
        ):
            raise ValueError("expected an explicit date and zone")
        return datetime.fromisoformat(value) if isinstance(value, str) else value

    @model_validator(mode="after")
    def paired(self) -> Self:
        if any(
            self.cloud_processing != (s is not None)
            for s in (self.cloud_provider, self.cloud_region)
        ) or len(set(self.approved_asset_sha256)) != len(self.approved_asset_sha256):
            raise ValueError("ambiguous consent scope")
        return self

    def require_local(self, reference: str, source: Digest) -> None:
        if (
            self.withdrawn
            or not self.adult_confirmed
            or not self.local_processing
            or self.consent_ref != reference
            or source not in self.approved_asset_sha256
        ):
            raise ValueError("local use denied")


class Job(Record):
    schema_version: Literal["1.0"]
    job_id: JobId
    current_run_id: UUID4
    title: Title
    source_sha256: Digest
    proxy_sha256: Digest | None
    duration_ms: Time | None
    config_hash: Digest
    pipeline_version: Statement
    status: Phase
    revision: Count
    error_code: Label | None
    consent_ref: Label

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if (self.status == "FAILED") != (self.error_code is not None) or (
            self.status not in ("CREATED", "FAILED", "CANCELLED", "DELETING", "DELETED")
            and (not self.duration_ms or self.proxy_sha256 is None)
        ):
            raise ValueError("inconsistent job status")
        return self


class Asset(Record):
    asset_id: Label
    key: str = Field(min_length=1, max_length=500)
    sha256: Digest
    bytes: int = Field(gt=0, le=100000000)
    content_type: Literal["application/json", "image/jpeg", "video/mp4", "text/vtt"]


class Inventory(Record):
    schema_version: Literal["1.0"]
    job_id: JobId
    run_id: UUID4
    pipeline_version: Statement
    assets: tuple[Asset, ...] = Field(max_length=150)

    @model_validator(mode="after")
    def scoped(self) -> Self:
        if any(
            len(set(values)) != len(self.assets)
            for values in ([a.key for a in self.assets], [a.asset_id for a in self.assets])
        ):
            raise ValueError("duplicate asset")
        prefix = f"private/{self.job_id}/{self.run_id}/"
        for a in self.assets:
            if not a.key.startswith(prefix) or any(
                not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", segment)
                for segment in a.key[len(prefix) :].split("/")
            ):
                raise ValueError("unsafe asset key")
        return self


class Manifest(Inventory):
    source_sha256: Digest
    proxy_sha256: Digest
    duration_ms: Time = Field(gt=0)
    config_hash: Digest
    prompt_hash: Digest
    consent_ref: Label
    cue_ids: tuple[CueId, ...] = Field(max_length=12)

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if len(set(self.cue_ids)) != len(self.cue_ids):
            raise ValueError("duplicate cue")
        return self


class Call(Record):
    cue_id: CueId
    slot: int = Field(ge=1, le=2)
    status: Literal["SUCCESS", "FAILED", "UNKNOWN_TIMEOUT", "REPAIR"]
    input_tokens: Count | None
    output_tokens: Count | None
    latency_ms: Count
    cost_reserved_microusd: Count
    error_code: Label | None

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if (self.status in ("FAILED", "UNKNOWN_TIMEOUT")) != (self.error_code is not None) or (
            self.status == "REPAIR" and self.slot != 2
        ):
            raise ValueError("inconsistent call")
        return self


class Trace(Record):
    schema_version: Literal["1.0"]
    run_id: UUID4
    provider: Literal["local-vlm", "bedrock-converse", "strands-bedrock"]
    route: Literal["A", "B", "C"]
    model_id: Statement
    model_revision: Statement | None
    region: Label | None
    config_hash: Digest
    prompt_hash: Digest
    git_sha: str = Field(pattern=r"^[a-f0-9]{7,40}$")
    stage_times_ms: dict[Label, Count]
    calls: tuple[Call, ...] = Field(max_length=24)
    cost_estimate_microusd: Count | None
    cost_basis: str | None = Field(min_length=1, max_length=500)
    cached: bool
    abstentions: Count
    validation_failures: Count

    @model_validator(mode="after")
    def orderly(self) -> Self:
        local = self.route == "C"
        if (
            (self.provider == "local-vlm") != local
            or (self.region is None) != local
            or (
                local
                and (
                    self.cost_estimate_microusd not in (None, 0)
                    or any(c.cost_reserved_microusd for c in self.calls)
                )
            )
            or (self.cost_estimate_microusd is not None and not self.cost_basis)
        ):
            raise ValueError("incompatible provider or cost")
        prior: dict[str, Call] = {}
        for c in self.calls:
            old = prior.get(c.cue_id)
            if c.slot != (old.slot + 1 if old else 1) or (old and old.status != "FAILED"):
                raise ValueError("missing, repeated or extraneous slot")
            if old:
                invalid = bool(re.fullmatch(r"V(?:0[1-9]|1[0-5])", old.error_code or ""))
                if (not invalid and old.error_code != "THROTTLED") or (
                    c.status in ("REPAIR", "SUCCESS") and invalid != (c.status == "REPAIR")
                ):
                    raise ValueError("unjustified retry")
            prior[c.cue_id] = c
        return self


class Source(Record):
    sha256: Digest
    proxy_sha256: Digest
    duration_ms: Time = Field(gt=0)
    language: str = Field(min_length=1, max_length=16)
    transcript_source: Literal["ASR", "HUMAN"]


class Ingredient(Record):
    name: Label
    amounts: tuple[Amount, ...] = Field(max_length=16)
    amount_status: Literal["STATED", "NOT_ESTABLISHED", "CONFLICTING", "USER_CONFIRMED"]

    @model_validator(mode="after")
    def status_matches(self) -> Self:
        expected = (
            "NOT_ESTABLISHED"
            if not self.amounts
            else "CONFLICTING"
            if len({(a.value, a.unit) for a in self.amounts}) > 1
            else "USER_CONFIRMED"
            if any(a.source_type == "USER_CONFIRMED" for a in self.amounts)
            else "STATED"
        )
        if expected != self.amount_status or any(a.ingredient != self.name for a in self.amounts):
            raise ValueError("wrong ingredient summary")
        return self


class Recipe(Record):
    title: Title
    ingredients_mentioned: tuple[Ingredient, ...] = Field(max_length=100)
    cue_cards: tuple[CueCard, ...] = Field(max_length=12)

    @model_validator(mode="after")
    def matches(self) -> Self:
        names = {m.name for m in self.ingredients_mentioned}
        if len(names) != len(self.ingredients_mentioned) or any(
            a.ingredient not in names for c in self.cue_cards for a in c.explicit_amounts
        ):
            raise ValueError("changed ingredient inventory")
        for m in self.ingredients_mentioned:
            if m.amounts != tuple(
                a for c in self.cue_cards for a in c.explicit_amounts if a.ingredient == m.name
            ):
                raise ValueError("unbound amount")
        return self


class Rejected(Record):
    cue_id: CueId | None
    error_codes: tuple[Label, ...] = Field(min_length=1, max_length=20)
    reason: str = Field(min_length=1, max_length=500)


class Stats(Record):
    cue_count: int = Field(ge=0, le=12)
    unknown_count: Count
    abstentions: Count
    validation_failures: Count
    truncated_cues: Count


class Result(Inventory):
    source: Source
    recipe: Recipe
    rejections: tuple[Rejected, ...] = Field(max_length=12)
    stats: Stats
    trace: Trace

    @model_validator(mode="after")
    def joined(self) -> Self:
        cards = self.recipe.cue_cards
        names = [c.cue_id for c in cards]
        rejected = [r.cue_id for r in self.rejections if r.cue_id]
        if (
            self.trace.run_id != self.run_id
            or names != sorted(names)
            or len(names + rejected) > 12
            or len(set(names + rejected)) != len(names + rejected)
            or any(c.cue_id not in names + rejected for c in self.trace.calls)
        ):
            raise ValueError("unbound trace or repeated cue")
        abstained = sum(c.visibility == "UNCLEAR" for c in cards)
        failures = len(self.rejections) + sum(not c.validation.passed for c in cards)
        if (
            self.stats.cue_count != len(cards)
            or self.stats.unknown_count != sum(len(c.unknowns) for c in cards)
            or self.stats.abstentions != abstained
            or self.trace.abstentions != abstained
            or self.stats.validation_failures != failures
            or self.trace.validation_failures != failures
        ):
            raise ValueError("incorrect result counts")
        last = -1
        for card in cards:
            if (
                card.start_ms < last
                or card.end_ms > self.source.duration_ms
                or card.transcript_source != self.source.transcript_source
                or card.language not in (None, self.source.language)
                or (
                    card.selected_timestamp_ms is not None
                    and card.selected_timestamp_ms >= self.source.duration_ms
                )
            ):
                raise ValueError("wrong timeline")
            last = card.start_ms
            attempts = [c for c in self.trace.calls if c.cue_id == card.cue_id]
            provider = card.provider
            if provider:
                if (
                    provider.id != self.trace.provider
                    or provider.model_id != self.trace.model_id
                    or not attempts
                    or (card.selected_frame_id and attempts[-1].status not in ("SUCCESS", "REPAIR"))
                ):
                    raise ValueError("unsupported provider attribution")
            elif attempts:
                raise ValueError("missing receipt")
        return self


def validate_run(job: Job, manifest: Manifest, result: Result, assets: Mapping[str, bytes]) -> None:
    if (
        job.status != "READY"
        or job.job_id != manifest.job_id
        or result.job_id != manifest.job_id
        or job.current_run_id != manifest.run_id
        or result.run_id != manifest.run_id
        or job.source_sha256 != manifest.source_sha256
        or result.source.sha256 != manifest.source_sha256
        or job.proxy_sha256 != manifest.proxy_sha256
        or result.source.proxy_sha256 != manifest.proxy_sha256
        or job.duration_ms != manifest.duration_ms
        or result.source.duration_ms != manifest.duration_ms
        or job.config_hash != manifest.config_hash
        or result.trace.config_hash != manifest.config_hash
        or result.trace.prompt_hash != manifest.prompt_hash
        or job.consent_ref != manifest.consent_ref
        or job.pipeline_version != manifest.pipeline_version
        or result.pipeline_version != manifest.pipeline_version
        or job.title != result.recipe.title
        or manifest.assets != result.assets
    ):
        raise ValueError("run identity mismatch")
    ids = [c.cue_id for c in result.recipe.cue_cards] + [
        r.cue_id for r in result.rejections if r.cue_id
    ]
    if tuple(sorted(ids)) != manifest.cue_ids or {a.key for a in manifest.assets} != set(assets):
        raise ValueError("incomplete run")
    for a in manifest.assets:
        data = assets[a.key]
        if len(data) != a.bytes or hashlib.sha256(data).hexdigest() != a.sha256:
            raise ValueError("changed run asset")


MODELS: dict[str, type[Record]] = {
    "job": Job,
    "manifest": Manifest,
    "consent": Consent,
    "trace": Trace,
    "result": Result,
}
