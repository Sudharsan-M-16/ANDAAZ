"""Offline review of a specific set of bytes. This module has no transport."""

from typing import Literal, Self

from pydantic import Field, model_validator

from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Record
from andaaz.v1_public import Path as PublicPath
from andaaz.v1_run import Consent, Label


class Asset(Record):
    name: PublicPath
    size: int = Field(gt=0, le=100_000_000)
    digest: Digest


class Destination(Record):
    """Describe the output independently of the operator's permission record."""

    version: Label
    purpose: Literal["site", "competition", "provider"]
    source: Digest
    proof: Digest
    voice: bool
    face: bool
    region: Label | None
    provider: Label | None
    assets: tuple[Asset, ...] = Field(min_length=1, max_length=149)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        names = [item.name.casefold() for item in self.assets]
        if names != sorted(set(names)) or any(b.startswith(a + "/") for a in names for b in names):
            raise ValueError("duplicate, overlapping or unordered public files")
        if any(
            (part is not None) != (self.purpose == "provider")
            for part in (self.provider, self.region)
        ):
            raise ValueError("wrong provider scope")
        return self

    def review_key(self, consent: Consent) -> str:
        return fingerprint(
            "derivative-v1", self.model_dump(mode="json"), consent.model_dump(mode="json")
        )


class Review(Record):
    """Supplied separately by an authorized reviewer, never inferred by the renderer."""

    consent: Consent
    review_key: Digest
    reviewed: bool


def authorize(destination: Destination, review: Review | None, reference: str) -> None:
    if review is None:
        raise ValueError("separate review required")
    consent = review.consent
    consent.require_local(reference, destination.source)
    if (
        not review.reviewed
        or (destination.voice and not consent.voice_allowed)
        or (destination.face and not consent.face_allowed)
        or (destination.purpose == "site" and not consent.public_site)
        or (destination.purpose == "competition" and not consent.competition_video)
        or (
            destination.purpose == "provider"
            and (
                not consent.cloud_processing
                or destination.region != consent.cloud_region
                or destination.provider != consent.cloud_provider
            )
        )
        or not {item.digest for item in destination.assets} <= set(consent.approved_asset_sha256)
        or review.review_key != destination.review_key(consent)
    ):
        raise ValueError("derivative approval mismatch")
