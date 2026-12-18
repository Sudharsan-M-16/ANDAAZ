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


class Utterance(Record):
    start_ms: Millis
    end_ms: Millis
    text: str = Field(max_length=500, pattern=r"\S")

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.end_ms <= self.start_ms:
            raise ValueError("empty or reversed utterance")
        return self


class Asr(Record):
    kind: Literal["asr"]
    engine: Literal["faster-whisper"]
    version: ShortText
    model: Literal["Systran/faster-whisper-small.en"]
    revision: str = Field(pattern=r"^[a-f0-9]{40}$")
    audio_sha256: Digest
    config_sha256: Digest


class Subtitles(Record):
    kind: Literal["subtitles"]
    file_sha256: Digest
    language: ShortText


class Transcript(Record):
    source_sha256: Digest
    provenance: Annotated[Asr | Subtitles, Field(discriminator="kind")]
    utterances: tuple[Utterance, ...] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def chronological(self) -> Self:
        last = 0
        for line in self.utterances:
            if line.start_ms < last:
                raise ValueError("overlapping or unordered transcript")
            last = line.end_ms
        return self


class Spoken(Record):
    kind: Literal["stated"]
    quote: ShortText


class Unknown(Record):
    kind: Literal["unknown"]


class Correction(Record):
    kind: Literal["human"]
    source_sha256: Digest
    utterance_index: int = Field(ge=0, lt=200)
    amount: ShortText
    reviewer: ShortText
    confirmed_at: str = Field(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
    reason: ShortText


Amount = Annotated[Spoken | Unknown | Correction, Field(discriminator="kind")]
Cue = Literal[
    "fry", "hydrate", "soften", "stir", "mix", "thicken", "season", "pour", "set", "action"
]
FrameId = Literal["A", "B", "C"]


class Sample(Record):
    frame_id: FrameId
    source_sha256: Digest
    at_ms: Millis
    sha256: Digest


# Closed, non-quantitative language. A photo cannot prove time, heat, taste or softness.
Observation = Literal[
    "Bubbles surround small pieces in the pan.",
    "Browned pieces are visible in the pan.",
    "Dark pieces fall into the pot.",
    "A container is held over the pot.",
    "Foam gathers around the grains.",
    "Orange lentils are visible in a pot.",
    "A stream of liquid enters the pot.",
    "Grains sit in a pool of liquid.",
    "A spoon holds a mound of grains.",
    "White granules fall into the pot.",
    "A spoon is in the mixture.",
    "Bubbles cover the surface.",
    "The mixture clings to a spoon.",
    "A trail is visible behind the spoon.",
    "Powder sits on the surface.",
    "The mixture falls into a dish.",
    "A mound of pudding sits in a dish.",
]


class Visual(Record):
    kind: Literal["visual"]
    frame_id: FrameId
    observation: Observation


class Abstain(Record):
    kind: Literal["abstain"]
    reason: Literal["unclear"]


class Decision(Record):
    """The entire output vocabulary of the vision provider."""

    choice: Annotated[Visual | Abstain, Field(discriminator="kind")]


class Unavailable(Record):
    kind: Literal["unavailable"]
    reason: Literal["invalid_response", "timeout", "provider_error"]


class Step(Record):
    cue: Cue
    utterance_index: int = Field(ge=0, lt=200)
    amounts: tuple[Amount, ...] = Field(min_length=1, max_length=10)


class Moment(Step):
    candidates: tuple[Sample, ...] = Field(min_length=1, max_length=3)
    alignment: Annotated[Visual | Abstain | Unavailable, Field(discriminator="kind")]

    @model_validator(mode="after")
    def linked(self) -> Self:
        ids = [sample.frame_id for sample in self.candidates]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate candidate identifier")
        if isinstance(self.alignment, Visual) and self.alignment.frame_id not in ids:
            raise ValueError("frame is not a candidate")
        return self


class ProviderInfo(Record):
    route: ShortText
    model: ShortText
    digest: Digest
    prompt_version: ShortText
    config_sha256: Digest
