"""Owner-only inputs and derived evidence. No catalog role or redistribution rights."""

import json
import os
import re
import subprocess
from collections.abc import Mapping, Sequence
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Any, Literal, Self

from pydantic import Field, field_validator, model_validator

from andaaz import voice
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
from andaaz.locate import Hit, Word, locate
from andaaz.media import (
    AUDIO,
    VIDEO,
    frame_path,
    read_image,
    video_args,
)
from andaaz.privacy import require_active
from andaaz.private_media import decoded_times, probe, transcode
from andaaz.speech import pcm, recognize
from andaaz.subprocesses import bounded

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


def check_partition(source_sha256: str) -> None:
    # Exact source and excerpt hashes, including recordings reserved after RC1.
    if source_sha256 in {
        held_out_source().sha256,
        "952aac51bdfd99d904183715b992bd5efa8b8d47f2bb12912fb5bb52a539777f",
        "4c24a66320a017ee77c3ca08dfd0a60ad96d5565e0c91a9c55cbe60483e823bf",
        "d830cf0e8df3d8681eb8b7d4cd2eb06cd4ce7f68ed058ffd7818d2f80d0f25ae",
    }:
        raise ValueError("held-out source is locked")
    require_active(source_sha256)


def authorize(path: Path, permit: Permit) -> None:
    check_partition(permit.sha256)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 100_000_000:
        raise ValueError("expected regular input up to 100 MB")
    if digest(path) != permit.sha256:
        raise ValueError("input identity mismatch")


def _seconds(s: object, *, signed: bool = False) -> Fraction:
    if (
        not isinstance(s, str)
        or not re.fullmatch(r"-?[0-9]{1,4}(?:\.[0-9]{1,9})?", s)
        or (not signed and s.startswith("-"))
    ):
        raise ValueError("invalid media time")
    return Fraction(s)


def shared_ms(container: str, streams: Sequence[Mapping[str, Any]]) -> int:
    """Floor the shared, aligned prefix exactly once, at a complete 24 fps boundary."""
    if sorted(s["codec_type"] for s in streams) != ["audio", "video"]:
        raise ValueError("expected one video and one audio stream")
    return _prefix(container, streams)


def _prefix(container: str, streams: Sequence[Mapping[str, Any]]) -> int:
    length = _seconds(container)
    if not 30 <= length <= 180:
        raise ValueError("expected 30 to 180 seconds")
    starts = [_seconds(s.get("start_time", "0"), signed=True) for s in streams]
    if max(starts) - min(starts) > Fraction(1, 24):
        raise ValueError("stream starts are misaligned")
    end = length
    for stream in streams:
        if "duration" in stream:
            end = min(end, _seconds(stream["duration"]))
        tag = stream.get("tags", {}).get("DURATION")
        if tag is not None:
            if not re.fullmatch(r"[0-9]{2}:[0-5][0-9]:[0-5][0-9](?:\.[0-9]{1,9})?", tag):
                raise ValueError("invalid end tag")
            hours, minutes, seconds = tag.split(":")
            end = min(end, int(hours) * 3600 + int(minutes) * 60 + _seconds(seconds))
    if end < 30:
        raise ValueError("expected 30 to 180 seconds")
    return int(end * 24) * 1000 // 24


MAX_PACKETS = 50_000


def packet_end_ms(report: str) -> int:
    """Conservative 24 fps end for untagged WebM with an overstated container duration."""
    rows = report.splitlines()
    if not 2 <= len(rows) <= MAX_PACKETS:
        raise ValueError("incomplete packet inventory")
    ends = {"0": Fraction(0), "1": Fraction(0)}
    for row in rows:
        index, stamp, length = row.split(",")
        duration = _seconds(length)
        if index not in ends or duration <= 0:
            raise ValueError("invalid packet")
        ends[index] = max(ends[index], _seconds(stamp, signed=True) + duration)
    end = min(ends.values())
    if end < 30:
        raise ValueError("expected 30 to 180 seconds")
    return int(end * 24) * 1000 // 24


def _webm_end(path: Path) -> int:
    # One extra record distinguishes an over-budget scan from a completed inventory.
    raw, _ = bounded(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-format_whitelist",
            "matroska,webm",
            "-read_intervals",
            f"%+#{MAX_PACKETS + 1}",
            "-show_entries",
            "packet=stream_index,pts_time,duration_time:packet_side_data=",
            "-of",
            "csv=p=0",
            str(path.resolve()),
        ],
        timeout=15,
        output_limit=MAX_PACKETS * 80,
    )
    return packet_end_ms(raw.decode("ascii"))


class NoSpeech(ValueError):
    """Recognition is unavailable. A private owner entry remains possible."""


class InvalidMedia(ValueError):
    """A probe failed before the first model operation."""


def inspect_input(path: Path) -> int:
    try:
        return inspect_tracks(path, allow_picture_only=False)[0]
    except NoSpeech:
        raise
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise InvalidMedia(str(error)) from error


def inspect_tracks(path: Path, *, allow_picture_only: bool) -> tuple[int, bool]:
    """Permit an isolated video track only for explicitly requested owner notes."""
    try:
        result, _ = bounded(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "mov,matroska,webm,ogg",
                "-show_entries",
                "format=duration,format_name:stream=codec_type,start_time,duration,width,height:stream_tags=DURATION",
                "-of",
                "json",
                str(path.resolve()),
            ],
            output_limit=64_000,
            timeout=15,
        )
        metadata = json.loads(result)
        info = metadata["format"]
        if not re.match(r"^(?:mov|matroska|ogg)(?:,|$)", info["format_name"]):
            raise ValueError("unsupported media")
        streams = metadata["streams"]
        picture_only = [s["codec_type"] for s in streams] == ["video"]
        if picture_only and not allow_picture_only:
            raise NoSpeech("no audio stream")
        duration = (
            _prefix(info["duration"], streams)
            if picture_only
            else shared_ms(info["duration"], streams)
        )
        if "webm" in info["format_name"] and any(
            "duration" not in stream and "DURATION" not in stream.get("tags", {})
            for stream in metadata["streams"]
        ):
            if picture_only:
                raise ValueError("no verified video end for untagged picture track")
            duration = min(duration, _webm_end(path))
        if picture_only:
            video = streams[0]
            if not (0 < video["width"] <= 3840 and 0 < video["height"] <= 2160):
                raise ValueError("unsupported picture dimensions")
        else:
            probe(path, round(float(info["duration"]) * 1000), excerpt_end=duration)
        return duration, not picture_only
    except (subprocess.SubprocessError, KeyError, OverflowError) as exc:
        raise ValueError("could not inspect the recording") from exc


def complete_ms(duration_ms: int) -> int:
    """End at the last whole 24 fps frame, conservatively expressed in ms."""
    return (duration_ms * 24 // 1000) * 1000 // 24


# The private proxy always carries 48 kHz Opus, normally in 20 ms packets.
# Even 180 seconds has fewer than 10,000 decoded audio frames.
MAX_AUDIO_FRAMES = 10_000


def audio_gaps(report: str, duration_ms: int) -> list[tuple[int, int]]:
    """Measure missing intervals in a normalized proxy, ignoring sub-packet jitter."""
    frames = report.splitlines()
    if not 1 <= len(frames) <= MAX_AUDIO_FRAMES:
        raise ValueError("invalid decoded audio frame count")
    end = previous = Fraction(0)
    gaps: list[tuple[int, int]] = []
    for index, row in enumerate(frames):
        stamp, count = row.split(",")
        start = _seconds(stamp, signed=True)
        if not re.fullmatch(r"[1-9][0-9]{0,2}", count) or int(count) > 960:
            raise ValueError("invalid Opus frame")
        if (index and start <= previous) or start - end < -Fraction(1, 50):
            raise ValueError("overlapping audio clock")
        if start - end > Fraction(1, 50):
            gaps.append((round(end * 1000), round(start * 1000)))
        previous = start
        end = start + Fraction(int(count), 48_000)
    if abs(end * 1000 - duration_ms) > 50 or sum(b - a for a, b in gaps) > 1000:
        raise ValueError("unresolved audio clock")
    return gaps


def _audio_track(folder: Path, duration_ms: int) -> None:
    clip = folder / VIDEO
    frames, _ = bounded(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-format_whitelist",
            "matroska,webm",
            "-select_streams",
            "a:0",
            "-read_intervals",
            f"%+#{MAX_AUDIO_FRAMES + 1}",
            "-show_entries",
            "frame=pts_time,nb_samples:frame_side_data=",
            "-of",
            "csv=p=0",
            str(clip.resolve()),
        ],
        timeout=15,
        output_limit=MAX_AUDIO_FRAMES * 80,
    )
    gaps = audio_gaps(frames.decode("ascii"), duration_ms)
    # Without clock compensation a WAV muxer concatenates packets across gaps.
    # Keep the old byte path on continuous recordings. No time stretching.
    sync = ("-af", "aresample=16000:async=1:first_pts=0:min_hard_comp=0.02") if gaps else ()
    transcode(
        clip,
        folder / AUDIO,
        0,
        "-t",
        f"{duration_ms}ms",
        "-map",
        "0:a:0",
        "-ac",
        "1",
        "-ar",
        "16000",
        *sync,
        "-c:a",
        "pcm_s16le",
    )
    samples = pcm(folder / AUDIO, duration_ms)
    if gaps:
        for start, end in gaps:
            if end - start > 40 and samples[(start + 15) * 16 : (end - 15) * 16].any():
                raise ValueError("unresolved audio clock")
        with (folder / "audio-gaps.json").open("x") as f:
            json.dump({"proxy_gaps_ms": gaps, "audio_sha256": digest(folder / AUDIO)}, f)
        print(f"Aligned speech with silence across {len(gaps)} audio gaps. Check the recording.")


def normalize(
    path: Path, folder: Path, source: LocalSource, *, picture_only: bool = False
) -> frozenset[int]:
    """Install outputs only after decoding, checking both clocks and rechecking the source."""
    with TemporaryDirectory(dir=folder) as temp:
        stage = Path(temp)
        times = _normalize(path, stage, source, picture_only=picture_only)
        if digest(path) != source.sha256:
            raise ValueError("recording changed during processing")
        targets = [VIDEO] if picture_only else [VIDEO, AUDIO]
        if (stage / "audio-gaps.json").exists():
            targets.append("audio-gaps.json")
        linked: list[str] = []
        try:
            for name in targets:
                os.link(stage / name, folder / name)
                linked.append(name)
        except BaseException:
            for name in linked:
                if (stage / name).samefile(folder / name):
                    (folder / name).unlink()
            raise
        return times


def _normalize(
    path: Path, folder: Path, source: LocalSource, *, picture_only: bool
) -> frozenset[int]:
    """Fit inside the frame without changing aspect ratio, preserving the full input."""
    args = tuple(
        a.replace(
            "fps=24,scale=960:540:flags=lanczos",
            "fps=24:start_time=0,scale=960:540:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos,pad=960:540:(ow-iw)/2:(oh-ih)/2",
        )
        for a in video_args(0)
    )
    if picture_only:
        # No generated audio or implication of recorded speech.
        audio = args.index("0:a:0")
        args = (*args[: audio - 1], *args[audio + 1 : args.index("-c:a")], "-an")
    duration = f"{source.end_ms}ms"
    transcode(path, folder / VIDEO, 0, "-t", duration, *args)
    if digest(path) != source.sha256:
        raise ValueError("recording changed during processing")
    if picture_only:
        # Check the stream shape first. decoded_times checks every frame and the final count.
        length, audio = inspect_tracks(folder / VIDEO, allow_picture_only=True)
        if audio or abs(length - source.end_ms) > 42:
            raise ValueError("picture-only timeline mismatch")
    else:
        probe(folder / VIDEO, source.end_ms)
    times = decoded_times(folder / VIDEO, source.end_ms)
    if not picture_only:
        _audio_track(folder, source.end_ms)
    return times


Clocks = tuple[tuple[Word, ...], ...]


class WordIndex(Record):
    transcript_sha256: Digest
    hits: tuple[Hit, ...] = Field(max_length=3600)

    @classmethod
    def build(cls, transcript: Transcript, clocks: Clocks) -> Self:
        return cls(
            transcript_sha256=fingerprint(transcript.model_dump()),
            hits=locate(transcript.utterances, clocks),
        )

    def verify(self, transcript: Transcript, clocks: Clocks) -> None:
        if self != self.build(transcript, clocks):
            raise ValueError("unbound speech index")


def speech_with_clocks(folder: Path, source: LocalSource) -> tuple[Transcript, Clocks]:
    samples = pcm(folder / AUDIO, source.end_ms)
    if float((samples * samples).mean()) < 1e-8:
        raise NoSpeech("no audible signal")
    if not voice.activity(samples):
        raise NoSpeech("no speech detected")
    segments = tuple(recognize(samples))
    if not segments:
        raise NoSpeech("no timed speech recognized")
    lines = tuple(
        Utterance(start_ms=round(s.start * 1000), end_ms=round(s.end * 1000), text=s.text.strip())
        for s in segments
    )
    if any(line.end_ms > source.end_ms for line in lines):
        raise ValueError("speech falls outside the proxy")
    clocks = tuple(
        tuple(
            Word(text=w.word, start_ms=round(w.start * 1000), end_ms=round(w.end * 1000))
            for w in (getattr(segment, "words", None) or ())
        )
        for segment in segments
    )
    transcript = Transcript(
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
                "local-v2-english-int8-cpu6-words-beam5-temp0-unmerged",
                version("ctranslate2"),
                version("onnxruntime"),
                voice.VAD_SHA256,
                voice.OPTIONS,
            ),
        ),
    )
    return transcript, clocks


def speech(folder: Path, source: LocalSource) -> Transcript:
    return speech_with_clocks(folder, source)[0]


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
