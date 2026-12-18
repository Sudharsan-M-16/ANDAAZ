"""Local, bounded media preparation. No shell or model-supplied paths."""

import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Record, Sample, Source, Utterance
from andaaz.evidence import sample_times
from andaaz.inputs import digest, recording

VIDEO = "clip.webm"
AUDIO = "speech.wav"
_VIDEO_ARGS = (
    "-map",
    "0:v:0",
    "-map",
    "0:a:0",
    "-vf",
    "fps=24,scale=960:540:flags=lanczos,setsar=1",
    "-c:v",
    "libvpx-vp9",
    "-pix_fmt",
    "yuv420p",
    "-b:v",
    "0",
    "-crf",
    "32",
    "-g",
    "48",
    "-threads",
    "4",
    "-speed",
    "4",
    "-c:a",
    "libopus",
    "-b:a",
    "96k",
)
_AUDIO_ARGS = ("-map", "0:a:0", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le")
_FRAME_ARGS = ("-frames:v", "1", "-vf", "scale=480:270:flags=lanczos", "-q:v", "3")
MAX_FRAME_BYTES = 200_000


def video_args(start_ms: int) -> tuple[str, ...]:
    # A cut between frames may otherwise start at PTS 1 while audio starts at 0.
    if start_ms:
        return tuple(arg.replace("fps=24,", "fps=24:start_time=0,") for arg in _VIDEO_ARGS)
    return _VIDEO_ARGS


class Media(Record):
    source_sha256: Digest
    video_sha256: Digest
    audio_sha256: Digest
    config_sha256: Digest
    ffmpeg: str


def probe(path: Path, expected_ms: int, *, excerpt_end: int | None = None) -> None:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-show_entries",
            "format=duration:stream=codec_type,width,height,nb_read_packets:stream_tags=DURATION",
            "-count_packets",
            "-of",
            "json",
            str(path.resolve()),
        ],
        timeout=15,
        capture_output=True,
        check=True,
    )
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    if sorted(s["codec_type"] for s in streams) != ["audio", "video"]:
        raise ValueError("expected one video and one audio stream")
    video = next(s for s in streams if s["codec_type"] == "video")
    if not (0 < video["width"] <= 3840 and 0 < video["height"] <= 2160):
        raise ValueError("unsupported dimensions")
    duration = round(float(data["format"]["duration"]) * 1000)
    if abs(duration - expected_ms) > 50:
        raise ValueError("media duration mismatch")
    for stream in streams:
        # WebM can declare a longer container duration than its picture track.
        stamp = stream.get("tags", {}).get("DURATION")
        if stamp:
            hours, minutes, seconds = stamp.split(":")
            end = round((3600 * int(hours) + 60 * int(minutes) + float(seconds)) * 1000)
            if end < (excerpt_end or expected_ms):
                raise ValueError("excerpt exceeds stream duration")
    if excerpt_end is None and int(video["nb_read_packets"]) != round(expected_ms * 24 / 1000):
        raise ValueError("incomplete normalized video")


def transcode(path: Path, out: Path, start: int, *args: str) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-n",
            "-protocol_whitelist",
            "file",
            *(["-ss", f"{start}ms"] if start else []),
            "-i",
            str(path.resolve()),
            "-map_metadata",
            "-1",
            "-bitexact",
            *args,
            str(out.resolve()),
        ],
        check=True,
        timeout=300,
    )


def prepare(source: Source, *, evaluation: bool = False) -> tuple[Path, Media]:
    path = recording(source, evaluation=True) if evaluation else recording(source)
    probe(path, source.duration_ms, excerpt_end=source.end_ms)
    version = subprocess.check_output(["ffmpeg", "-version"], timeout=5, text=True).splitlines()[0]
    key = fingerprint(
        source.sha256,
        source.start_ms,
        source.end_ms,
        version,
        video_args(source.start_ms),
        _AUDIO_ARGS,
        _FRAME_ARGS,
    )
    folder = Path("data/processed") / key
    manifest = folder / "media.json"
    if manifest.is_file():
        media = Media.model_validate_json(manifest.read_bytes())
        if (
            media.config_sha256 != key
            or media.source_sha256 != source.sha256
            or digest(folder / VIDEO) != media.video_sha256
            or digest(folder / AUDIO) != media.audio_sha256
        ):
            raise ValueError("media cache integrity failure")
        return folder, media
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder) as scratch:
        tmp = Path(scratch)
        for name, args in [(AUDIO, _AUDIO_ARGS), (VIDEO, video_args(source.start_ms))]:
            transcode(path, tmp / name, source.start_ms, "-t", f"{source.length_ms}ms", *args)
        probe(tmp / VIDEO, source.length_ms)
        media = Media(
            source_sha256=source.sha256,
            audio_sha256=digest(tmp / AUDIO),
            video_sha256=digest(tmp / VIDEO),
            config_sha256=key,
            ffmpeg=version,
        )
        (tmp / "media.json").write_text(media.model_dump_json(indent=2) + "\n")
        for name in (AUDIO, VIDEO, "media.json"):
            (tmp / name).replace(folder / name)
    return folder, media


def frame_path(folder: Path, at_ms: int) -> Path:
    return folder / f"frame-{at_ms}.jpg"


def decoded_times(path: Path, length_ms: int) -> frozenset[int]:
    """Verify the eighth-second sampling grid against decoded presentation times."""
    data = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-select_streams",
            "v:0",
            "-show_frames",
            "-show_entries",
            "frame=best_effort_timestamp_time",
            "-of",
            "json",
            str(path.resolve()),
        ],
        timeout=90,
    )
    times = [
        round(float(frame["best_effort_timestamp_time"]) * 1000)
        for frame in json.loads(data)["frames"]
    ]
    if len(times) != round(length_ms * 24 / 1000) or any(
        abs(t - index * 1000 / 24) > 0.51 for index, t in enumerate(times)
    ):
        raise ValueError("decoded times do not match the normalized 24 fps timeline")
    return frozenset(times)


def read_image(path: Path) -> bytes:
    if not path.is_file() or not 0 < path.stat().st_size <= MAX_FRAME_BYTES or path.is_symlink():
        raise ValueError("unsafe or oversized frame")
    content = path.read_bytes()
    if not content.startswith(b"\xff\xd8") or not content.endswith(b"\xff\xd9"):
        raise ValueError("incomplete JPEG frame")
    return content


def candidates(folder: Path, source: Source, line: Utterance) -> tuple[Sample, ...]:
    samples: list[Sample] = []
    for label, timestamp in sample_times(line, source.start_ms):
        if not source.start_ms <= line.start_ms <= timestamp < line.end_ms <= source.end_ms:
            raise ValueError("invalid sample time")
        path = frame_path(folder, timestamp)
        # Recreate inexpensive stills from the verified clip before consulting the vision cache.
        with TemporaryDirectory(dir=folder) as scratch:
            temp = Path(scratch) / "frame.jpg"
            transcode(folder / VIDEO, temp, timestamp - source.start_ms, *_FRAME_ARGS)
            sha = hashlib.sha256(read_image(temp)).hexdigest()
            temp.replace(path)
        samples.append(
            Sample(frame_id=label, source_sha256=source.sha256, at_ms=timestamp, sha256=sha)
        )
    return tuple(samples)
