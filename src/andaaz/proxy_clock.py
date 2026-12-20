"""Optional H.264 interchange clock for an authorized private recording."""

import json
import re
import shutil
from fractions import Fraction
from pathlib import Path
from typing import Annotated, Any, Literal, Self

import numpy as np
from numpy.typing import NDArray
from pydantic import Field, model_validator

from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Record
from andaaz.inputs import digest
from andaaz.local import LocalSource, normalize
from andaaz.media import AUDIO
from andaaz.speech import pcm
from andaaz.subprocesses import bounded

PROXY = "proxy.mp4"
type Rotation = Literal[0, 90, -90, 180, -180]
type Shift = Annotated[int, Field(ge=-100, le=100)] | None
type Checks = tuple[Shift, Shift, Shift]
type Samples = NDArray[np.float32]


class Bounds(Record):
    frames: int = Field(ge=900, le=5400)
    audio_start_ms: int = Field(ge=-2000, le=2000)

    @property
    def length_ms(self) -> int:
        return round(Fraction(self.frames * 1000, 30))

    @property
    def playback_ms(self) -> int:
        # The existing player uses its own complete 24 fps frames and eighth-second ticks.
        return (self.frames * 24 // 30) * 1000 // 24


class Clock(Record):
    version: Literal["local-cfr-1"] = "local-cfr-1"
    source: Digest
    proxy: Digest
    presentation: Digest
    rotation: Rotation
    bounds: Bounds
    proxy_shift_ms: Checks
    playback_shift_ms: Checks

    @model_validator(mode="after")
    def matches(self) -> Self:
        expected = tuple(round(i * 1000 / 30) for i in range(self.bounds.frames))
        if self.presentation != fingerprint(expected):
            raise ValueError("presentation digest mismatch")
        _verify_drift(self.proxy_shift_ms)
        _verify_drift(self.playback_shift_ms)
        return self


def _verify_drift(checks: Checks) -> None:
    measured = [d for d in checks if d is not None]
    if measured and max(measured) - min(measured) > 100:
        raise ValueError("audio drift exceeded 100 ms")


def _seconds(raw: str) -> Fraction:
    if not re.fullmatch(r"-?[0-9]{1,4}(?:\.[0-9]{1,9})?", raw):
        raise ValueError("invalid timing metadata")
    return Fraction(raw)


def limits(
    duration: str, video_start: str, video_length: str, audio_start: str, audio_length: str
) -> Bounds:
    length, vs, vl, aus, al = map(
        _seconds, (duration, video_start, video_length, audio_start, audio_length)
    )
    origin = min(vs, aus)
    end = min(vs + vl, aus + al) - origin
    if (
        not 30 <= length <= 180
        or abs(vs - aus) > 2
        or origin < 0
        or max(vs + vl, aus + al) - origin > length + Fraction(1, 10)
    ):
        raise ValueError("unsupported input timeline")
    return Bounds(frames=int(30 * min(end, length)), audio_start_ms=round(1000 * (aus - vs)))


def timeline(stamps: list[str], base: Fraction, frames: int) -> tuple[int, ...]:
    """Read actual decoded ticks. Constant average frame rate alone is insufficient."""
    if len(stamps) != frames or not 900 <= frames <= 5400 or base <= 0:
        raise ValueError("incomplete presentation clock")
    times: list[int] = []
    for index, raw in enumerate(stamps):
        t = int(raw) * base
        if t * 30 != index:
            raise ValueError("nonuniform presentation time")
        times.append(round(t * 1000))
    return tuple(times)


def _envelope(signal: Samples) -> NDArray[np.float64]:
    if signal.ndim != 1 or not np.isfinite(signal).all():
        raise ValueError("invalid waveform")
    frames = signal[: len(signal) // 16 * 16].astype(np.float64).reshape(-1, 16)
    # Slide the 10 ms energy window by 1 ms so that a shift just over 100 ms
    # cannot round back inside the threshold.
    return np.sqrt(np.convolve(np.mean(frames**2, axis=1), np.full(10, 0.1), mode="valid"))


def _delay(a: NDArray[np.float64], b: NDArray[np.float64]) -> Shift:
    # Compare 10 ms energy windows with silence at the edges. Constant signals have
    # no reliable landmark. A weak or contradictory match cannot establish sync.
    levels = (float(np.mean(a * a)), float(np.mean(b * b)))
    if max(levels) < 1e-8:
        return None
    if min(levels) < 1e-8 or max(levels) > min(levels) * 4:
        raise ValueError("missing or changed audio")
    if float(np.std(a)) < 0.025 * float(np.mean(a)):
        if float(np.std(b)) > 0.1 * float(np.mean(b)):
            raise ValueError("unexplained audio change")
        return None
    padded = np.pad(b, (250, 250))
    norm = float(np.sqrt(np.sum(a * a) * np.sum(b * b)))
    offsets = [float(np.sum(a * padded[i : i + len(a)])) / norm for i in range(501)]
    lag = min(range(-250, 251), key=lambda i: (-offsets[250 + i], abs(i)))
    if offsets[250 + lag] < 0.9 or abs(lag) > 100:
        raise ValueError("audio match missing or shifted over 100 ms")
    return lag


def alignment(reference: Samples, actual: Samples) -> Checks:
    if not 30 * 16000 <= len(reference) <= 180 * 16000 or abs(len(reference) - len(actual)) > 800:
        raise ValueError("incomplete waveform")
    n = min(len(reference), len(actual))
    a, b = _envelope(reference[:n]), _envelope(actual[:n])
    first, last = len(a) // 3, 2 * len(a) // 3
    checks = (
        _delay(a[:first], b[:first]),
        _delay(a[first:last], b[first:last]),
        _delay(a[last:], b[last:]),
    )
    _verify_drift(checks)
    return checks


# Keep this path separate from the original 24 fps decoder and its cached studies.
_INPUT = ("-protocol_whitelist", "file", "-format_whitelist", "mov")


def _probe(path: Path) -> tuple[Bounds, Rotation, dict[str, Any], dict[str, Any]]:
    raw, _ = bounded(
        [
            "ffprobe",
            "-v",
            "error",
            *_INPUT,
            "-show_entries",
            "format=duration,start_time:stream=codec_type,codec_name,width,height,sample_aspect_ratio,start_time,duration,time_base,sample_rate,channels:stream_side_data=rotation",
            "-of",
            "json",
            str(path.resolve()),
        ],
        timeout=15,
        output_limit=64000,
    )
    data = json.loads(raw)
    streams = {s["codec_type"]: s for s in data["streams"]}
    if len(data["streams"]) != 2 or set(streams) != {"audio", "video"}:
        raise ValueError("expected a single audio and video track")
    picture, audio = streams["video"], streams["audio"]
    rotation = next(
        (s["rotation"] for s in picture.get("side_data_list", []) if "rotation" in s), 0
    )
    if (
        not 0 < picture["width"] <= 3840
        or not 0 < picture["height"] <= 2160
        or picture.get("sample_aspect_ratio", "1:1") != "1:1"
        or not 1 <= audio["channels"] <= 8
        or not 8000 <= int(audio["sample_rate"]) <= 192000
        or rotation not in (0, 90, -90, 180, -180)
        or _seconds(data["format"]["start_time"])
        != min(_seconds(s["start_time"]) for s in streams.values())
    ):
        raise ValueError("unsupported tracks or origin")
    return (
        limits(
            data["format"]["duration"],
            picture["start_time"],
            picture["duration"],
            audio["start_time"],
            audio["duration"],
        ),
        rotation,
        picture,
        audio,
    )


def _encode(source: Path, dest: Path, clock: Bounds) -> None:
    # FFmpeg applies the display matrix before scaling. Insert black in front of
    # late video instead of presenting the first recorded scene before its time.
    delay = round(Fraction(max(0, -clock.audio_start_ms) * 30, 1000))
    video = (
        f"fps=fps=30:round=near,setpts=PTS-STARTPTS,tpad=start={delay}:color=black,"
        "scale=960:540:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos,"
        "pad=960:540:(ow-iw)/2:(oh-ih)/2,setsar=1"
    )
    bounded(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-n",
            *_INPUT,
            "-copyts",
            "-start_at_zero",
            "-threads",
            "4",
            "-i",
            str(source.resolve()),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-bitexact",
            "-vf",
            video,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-maxrate",
            "1450k",
            "-bufsize",
            "2900k",
            "-g",
            "60",
            "-bf",
            "0",
            "-pix_fmt",
            "yuv420p",
            "-threads",
            "4",
            "-af",
            "aresample=48000:async=1:first_pts=0:min_hard_comp=0.01",
            "-ac",
            "1",
            "-ar",
            "48000",
            "-c:a",
            "aac",
            "-b:a",
            "96k",
            "-t",
            f"{clock.frames * 1000000 // 30}us",
            "-fs",
            "40000000",
            "-movflags",
            "+faststart",
            str(dest.resolve()),
        ],
        timeout=90,
        output_limit=0,
    )
    if dest.stat().st_size > 40_000_000:
        raise ValueError("large proxy")


def _check_output(path: Path, bounds: Bounds) -> tuple[int, ...]:
    observed, rotation, video, audio = _probe(path)
    if (
        rotation
        or video["codec_name"] != "h264"
        or audio["codec_name"] != "aac"
        or video["width"] != 960
        or video["height"] != 540
        or audio["sample_rate"] != "48000"
        or audio["channels"] != 1
        or _seconds(video["start_time"])
        or _seconds(audio["start_time"])
        or abs(observed.length_ms - bounds.length_ms) > 34
        or abs(_seconds(audio["duration"]) * 1000 - bounds.length_ms) > 40
    ):
        raise ValueError("invalid encoded proxy")
    raw, _ = bounded(
        [
            "ffprobe",
            "-v",
            "error",
            *_INPUT,
            "-select_streams",
            "v:0",
            "-read_intervals",
            "%+#5401",
            "-show_entries",
            "frame=pts:frame_side_data=",
            "-of",
            "json",
            str(path.resolve()),
        ],
        timeout=45,
        output_limit=1000000,
    )
    return timeline(
        [f["pts"] for f in json.loads(raw)["frames"]], Fraction(video["time_base"]), bounds.frames
    )


def _signal(path: Path, duration_ms: int, offset_ms: int) -> Samples:
    """Place unpadded samples at the original start independently from the resampler clock."""
    raw, _ = bounded(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            *_INPUT,
            "-i",
            str(path.resolve()),
            "-map",
            "0:a:0",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-t",
            f"{duration_ms}ms",
            "-f",
            "s16le",
            "-",
        ],
        timeout=25,
        output_limit=6_000_000,
    )
    values = np.frombuffer(raw, dtype="<i2").astype(np.float32) / np.float32(32768)
    pad = max(0, offset_ms) * 16
    size = duration_ms * 16
    if len(values) + pad < size - 800:
        raise ValueError("incomplete speech clock")
    return np.pad(values, (pad, max(0, size - pad - len(values))))[:size]


def prepare_proxy(source: Path, stage: Path, source_hash: Digest) -> Clock:
    """Create both views in the caller's temporary owner directory, or reject the entire run."""
    if shutil.disk_usage(stage).free < 2_000_000_000 or digest(source) != source_hash:
        raise ValueError("insufficient space or mismatched source")
    bounds, rotation, _, _ = _probe(source)
    path = stage / PROXY
    _encode(source, path, bounds)
    ticks = _check_output(path, bounds)
    reference = _signal(source, bounds.playback_ms, bounds.audio_start_ms)
    shift = alignment(reference, _signal(path, bounds.playback_ms, 0))
    key = digest(path)
    normalize(
        path,
        stage,
        LocalSource(
            dish="Playback", credit="Local derivative", sha256=key, end_ms=bounds.playback_ms
        ),
    )
    playback = alignment(reference, pcm(stage / AUDIO, bounds.playback_ms))
    if digest(source) != source_hash:
        raise ValueError("source changed")
    return Clock(
        source=source_hash,
        proxy=key,
        presentation=fingerprint(ticks),
        bounds=bounds,
        rotation=rotation,
        proxy_shift_ms=shift,
        playback_shift_ms=playback,
    )
