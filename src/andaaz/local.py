"""Owner-only inputs and derived evidence. No catalog role or redistribution rights."""

import json
import re
import subprocess
from importlib.metadata import version
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from andaaz.cache import fingerprint
from andaaz.contracts import (
    Asr,
    Digest,
    Moment,
    ProviderInfo,
    Record,
    Sample,
    Transcript,
    Utterance,
)
from andaaz.evidence import MAX_CUES, detect, sample_times
from andaaz.inputs import ASR_REVISION, digest, held_out_source
from andaaz.media import (
    AUDIO,
    VIDEO,
    decoded_times,
    frame_path,
    probe,
    read_image,
    transcode,
    video_args,
)
from andaaz.speech import pcm, recognize

Text = Annotated[
    str, Field(max_length=400, pattern=r"^[^\p{C}\p{Zl}\p{Zp}\s][^\p{C}\p{Zl}\p{Zp}]*$")
]


class Permit(Record):
    """A separate local record. The operator is responsible for verifying authority."""

    authority: Literal["owner", "licensed"]
    local_processing: Literal[True]
    public_use: Literal[False]
    permission_ref: Text
    sha256: Digest
    dish: Text
    credit: Text

    @field_validator("local_processing", "public_use", mode="before")
    @classmethod
    def strict_flag(cls, value: object) -> bool:
        if not isinstance(value, bool):
            raise ValueError("permissions must be true or false")
        return value


class LocalSource(Record):
    role: Literal["private"] = "private"
    description: Literal["Private recording"] = "Private recording"
    dish: Text
    credit: Text
    sha256: Digest
    start_ms: Literal[0] = 0
    end_ms: int = Field(ge=30000, le=180000)


class LocalLesson(Record):
    """Independent private envelope. Public Result still requires a reviewed CC BY source."""

    schema_version: Literal[1] = 1
    source: LocalSource
    video_sha256: Digest
    transcript: Transcript
    provider: ProviderInfo
    moments: tuple[Moment, ...] = Field(max_length=MAX_CUES)

    @model_validator(mode="after")
    def linked(self) -> Self:
        if self.source.sha256 != self.transcript.source_sha256 or not isinstance(
            self.transcript.provenance, Asr
        ):
            raise ValueError("wrong ASR source")
        if any(u.end_ms > self.source.end_ms for u in self.transcript.utterances):
            raise ValueError("utterance outside local recording")
        for cue, step in zip(self.moments, detect(self.transcript), strict=True):
            if (cue.cue, cue.amounts, cue.utterance_index) != (
                step.cue,
                step.amounts,
                step.utterance_index,
            ):
                raise ValueError("unsupported speech or measure")
            line = self.transcript.utterances[step.utterance_index]
            if tuple((s.frame_id, s.at_ms) for s in cue.candidates) != sample_times(line, 0) or any(
                s.source_sha256 != self.source.sha256 or not line.start_ms <= s.at_ms < line.end_ms
                for s in cue.candidates
            ):
                raise ValueError("candidate source mismatch")
        return self


def authorize(path: Path, permit: Permit) -> None:
    if permit.sha256 == held_out_source().sha256:
        raise ValueError("held-out source is locked")
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 100_000_000:
        raise ValueError("expected regular input up to 100 MB")
    if digest(path) != permit.sha256:
        raise ValueError("input identity mismatch")


def inspect_input(path: Path) -> int:
    """Permit ordinary self-contained containers only, before any decoding or inference."""
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "mov,matroska,webm,ogg",
                "-show_entries",
                "format=duration,format_name",
                "-of",
                "json",
                str(path.resolve()),
            ],
            capture_output=True,
            timeout=15,
            check=True,
        )
        info = json.loads(result.stdout)["format"]
        if not re.match(r"^(?:mov|matroska|ogg)(?:,|$)", info["format_name"]):
            raise ValueError("unsupported media")
        duration = round(float(info["duration"]) * 1000)
        if not 30000 <= duration <= 180000:
            raise ValueError("expected 30 to 180 seconds")
        probe(path, duration, excerpt_end=duration)
        return duration
    except (subprocess.SubprocessError, KeyError, OverflowError) as exc:
        raise ValueError("could not inspect the recording") from exc


def complete_ms(duration_ms: int) -> int:
    """End at the last whole 24 fps frame, conservatively expressed in ms."""
    return (duration_ms * 24 // 1000) * 1000 // 24


def normalize(path: Path, folder: Path, source: LocalSource) -> frozenset[int]:
    """Fit inside the frame without changing aspect ratio, preserving the full input."""
    args = tuple(
        a.replace(
            "fps=24,scale=960:540:flags=lanczos",
            "fps=24:start_time=0,scale=960:540:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos,pad=960:540:(ow-iw)/2:(oh-ih)/2",
        )
        for a in video_args(0)
    )
    duration = f"{source.end_ms}ms"
    transcode(path, folder / VIDEO, 0, "-t", duration, *args)
    if digest(path) != source.sha256:
        raise ValueError("recording changed during processing")
    probe(folder / VIDEO, source.end_ms)
    times = decoded_times(folder / VIDEO, source.end_ms)
    transcode(
        folder / VIDEO,
        folder / AUDIO,
        0,
        "-t",
        duration,
        "-map",
        "0:a:0",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
    )
    return times


def speech(folder: Path, source: LocalSource) -> Transcript:
    samples = pcm(folder / AUDIO, source.end_ms)
    if float((samples * samples).mean()) < 1e-8:
        raise ValueError("no audible signal")
    lines = tuple(
        Utterance(start_ms=round(s.start * 1000), end_ms=round(s.end * 1000), text=s.text.strip())
        for s in recognize(samples)
    )
    if any(line.end_ms > source.end_ms for line in lines):
        raise ValueError("speech falls outside the proxy")
    return Transcript(
        source_sha256=source.sha256,
        utterances=lines,
        provenance=Asr(
            kind="asr",
            engine="faster-whisper",
            version=version("faster-whisper"),
            model="Systran/faster-whisper-small.en",
            revision=ASR_REVISION,
            audio_sha256=digest(folder / AUDIO),
            config_sha256=fingerprint(
                "local-v1-english-int8-cpu6-words-beam5-temp0-unmerged", version("ctranslate2")
            ),
        ),
    )


def frames(
    folder: Path, source: LocalSource, line: Utterance, times: frozenset[int]
) -> tuple[Sample, ...]:
    images: list[Sample] = []
    for letter, at in sample_times(line, 0):
        if at not in times or not line.start_ms <= at < line.end_ms:
            raise ValueError("frame outside the recorded interval")
        path = frame_path(folder, at)
        if not path.exists():
            transcode(
                folder / VIDEO,
                path,
                at,
                "-frames:v",
                "1",
                "-vf",
                "scale=480:270:flags=lanczos",
                "-q:v",
                "3",
            )
        read_image(path)
        images.append(
            Sample(frame_id=letter, source_sha256=source.sha256, at_ms=at, sha256=digest(path))
        )
    return tuple(images)
