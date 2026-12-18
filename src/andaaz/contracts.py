"""Validated, infrastructure-independent boundaries for future implementations."""

from pydantic import BaseModel, ConfigDict, Field


class MediaRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    request_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    prompt: str = Field(min_length=1, max_length=2000)
    seed: int = Field(ge=0, le=2**32 - 1)
