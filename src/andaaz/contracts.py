"""Immutable evidence boundaries. Times are integer milliseconds, end exclusive."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class MediaRequest(Record):
    request_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    prompt: str = Field(min_length=1, max_length=2000)
    seed: int = Field(ge=0, le=2**32 - 1)


Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
ShortText = Annotated[str, Field(min_length=1, max_length=160, pattern=r"\S")]
Millis = Annotated[int, Field(ge=0, le=3_600_000)]


class License(Record):
    """Only license terms reviewed for this slice are accepted."""

    id: Literal["CC-BY-3.0"]
    url: Literal["https://creativecommons.org/licenses/by/3.0/"]
    status: Literal["verified"]
    reviewer: ShortText
    reviewed_on: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    evidence_url: str = Field(
        pattern=r"^https://commons\.wikimedia\.org/w/index\.php\?title=File:[\w.-]+&oldid=\d+$"
    )


class Source(Record):
    role: Literal["development", "evaluation"]
    dish: ShortText
    description: ShortText
    title: ShortText
    creator: ShortText
    original_url: str = Field(pattern=r"^https://www\.youtube\.com/watch\?v=[\w-]{11}$")
    commons_url: str = Field(pattern=r"^https://commons\.wikimedia\.org/wiki/File:[\w.-]+\.webm$")
    download_url: str = Field(
        pattern=r"^https://upload\.wikimedia\.org/wikipedia/commons/[a-f0-9]/[a-f0-9]{2}/[\w.-]+\.webm$"
    )
    license: License
    bytes: int = Field(gt=0, le=250_000_000)
    commons_sha1: str = Field(pattern=r"^[a-f0-9]{40}$")
    sha256: Digest
    duration_ms: Millis
    start_ms: Millis
    end_ms: Millis
    transformations: str = Field(max_length=400, pattern=r"\S")

    @property
    def length_ms(self) -> int:
        return self.end_ms - self.start_ms

    @model_validator(mode="after")
    def check_source(self) -> Self:
        name = self.download_url.rsplit("/", 1)[1]
        if not self.commons_url.endswith(f"/File:{name}") or (
            f"title=File:{name}&" not in self.license.evidence_url
        ):
            raise ValueError("license evidence must name the same Commons file")
        if not 30_000 <= self.length_ms <= 180_000 or self.end_ms > self.duration_ms:
            raise ValueError("excerpt must be 30-180 seconds within the source")
        return self
