"""Finite media probes and exclusive output staging for the private 24 fps player."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from andaaz.alignment import unique_fields
from andaaz.media import AUDIO, MAX_FRAME_BYTES, VIDEO, read_image
from andaaz.subprocesses import bounded

_FORMATS = "mov,matroska,webm,ogg"
_MAX_VIDEO = 100_000_000
_MAX_AUDIO = 6_000_000  # 180 s x 16 kHz x 2 bytes and a WAV header.


def probe(path: Path, expected_ms: int, *, excerpt_end: int | None = None) -> None:
    """Require two streams with a complete common interval and a full proxy packet count."""
    raw, _ = bounded(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-format_whitelist",
            _FORMATS,
            "-show_entries",
            "format=duration:stream=codec_type,width,height,nb_read_packets:stream_tags=DURATION",
            "-count_packets",
            "-of",
            "json",
            str(path.resolve()),
        ],
        timeout=15,
        output_limit=64_000,
    )
    try:
        data = json.loads(raw, object_pairs_hook=unique_fields)
        streams = data["streams"]
        if sorted(item["codec_type"] for item in streams) != ["audio", "video"]:
            raise ValueError("expected one video and one audio stream")
        video = next(s for s in streams if s["codec_type"] == "video")
        if not (0 < video["width"] <= 3840 and 0 < video["height"] <= 2160):
            raise ValueError("unsupported dimensions")
        if abs(round(float(data["format"]["duration"]) * 1000) - expected_ms) > 50:
            raise ValueError("media duration mismatch")
        for stream in streams:
            if stamp := stream.get("tags", {}).get("DURATION"):
                hours, minutes, seconds = stamp.split(":")
                end = round((3600 * int(hours) + 60 * int(minutes) + float(seconds)) * 1000)
                if end < (excerpt_end or expected_ms):
                    raise ValueError("excerpt exceeds stream duration")
        if excerpt_end is None and int(video["nb_read_packets"]) != round(expected_ms * 24 / 1000):
            raise ValueError("incomplete normalized video")
    except (KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        raise ValueError("invalid stream inventory") from exc


def decoded_times(path: Path, length_ms: int) -> frozenset[int]:
    """Reject holes or extra frames. A 180 s clip has at most 4320 presentation times."""
    if not 0 < length_ms <= 180_000:
        raise ValueError("invalid playback duration")
    raw, _ = bounded(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-format_whitelist",
            "matroska,webm",
            "-select_streams",
            "v:0",
            "-show_frames",
            "-show_entries",
            "frame=best_effort_timestamp_time:frame_side_data=",
            "-of",
            "json",
            str(path.resolve()),
        ],
        timeout=90,
        output_limit=512_000,
    )
    try:
        frames = json.loads(raw, object_pairs_hook=unique_fields)["frames"]
        if len(frames) != round(length_ms * 24 / 1000):
            raise ValueError("incomplete decoded timeline")
        times = [round(float(frame["best_effort_timestamp_time"]) * 1000) for frame in frames]
    except (KeyError, TypeError, OverflowError, RecursionError) as exc:
        raise ValueError("invalid frame inventory") from exc
    if any(abs(t - index * 1000 / 24) > 0.51 for index, t in enumerate(times)):
        raise ValueError("decoded times do not match the normalized 24 fps timeline")
    return frozenset(times)


def transcode(path: Path, out: Path, start: int, *args: str) -> None:
    """Cap output in the kernel and never expose an encoder's in-progress file."""
    limit = (
        MAX_FRAME_BYTES
        if out.suffix == ".jpg"
        else {VIDEO: _MAX_VIDEO, AUDIO: _MAX_AUDIO}.get(out.name)
    )
    if limit is None or out.exists() or out.is_symlink():
        raise ValueError("invalid or occupied derivative")
    with TemporaryDirectory(dir=out.parent) as folder:
        temp = Path(folder) / ("render" + out.suffix)
        bounded(
            [
                "prlimit",
                f"--fsize={limit}",
                "--core=0",
                "--",
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-n",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                _FORMATS,
                *(["-ss", f"{start}ms"] if start else []),
                "-i",
                str(path.resolve()),
                "-map_metadata",
                "-1",
                "-bitexact",
                *args,
                str(temp.resolve()),
            ],
            timeout=300,
            output_limit=0,
        )
        if temp.is_symlink() or not temp.is_file() or not 0 < temp.stat().st_size <= limit:
            raise ValueError("missing or oversized derivative")
        if out.suffix == ".jpg":
            read_image(temp)
        os.link(temp, out)
