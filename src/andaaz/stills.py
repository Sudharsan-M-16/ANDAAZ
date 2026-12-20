"""Extract two JPEG renditions only at exact verified proxy presentation times."""

import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from andaaz.frame_grid import HEIGHT, WIDTH, Quality, measure
from andaaz.inputs import digest
from andaaz.local import check_partition
from andaaz.private_media import decoded_times
from andaaz.subprocesses import bounded

DISPLAY = (960, 540)
MODEL = (768, 432)
JPEG_LIMIT = 600_000


@dataclass(frozen=True)
class Proxy:
    path: Path
    sha256: str
    times: tuple[int, ...]

    @classmethod
    def open(cls, path: Path, sha256: str, duration: int) -> "Proxy":
        if not 0 < duration <= 180_000:
            raise ValueError("invalid duration")
        source = cls(path, sha256, ())
        source.check()
        times = tuple(sorted(decoded_times(path, duration)))
        source.check()
        return cls(path, sha256, times)

    def check(self) -> None:
        check_partition(self.sha256)
        if (
            self.path.is_symlink()
            or not self.path.is_file()
            or self.path.stat().st_size > 100_000_000
            or digest(self.path) != self.sha256
        ):
            raise ValueError("proxy identity mismatch")

    def _extract(self, wanted: tuple[int, ...], size: tuple[int, int], *, gray: bool) -> bytes:
        if not wanted:
            return b""
        limit = 12 * 62 if gray else 12 * 6
        indices = {t: i for i, t in enumerate(self.times)}
        if (
            len(wanted) > limit
            or wanted != tuple(sorted(set(wanted)))
            or any(t not in indices for t in wanted)
        ):
            raise ValueError("invalid source positions")
        self.check()
        # Select by verified decode index and recheck showinfo's independent clock.
        select = "+".join(f"eq(n\\,{indices[t]})" for t in wanted)
        scale = f"scale={size[0]}:{size[1]}:flags={'area' if gray else 'lanczos'}"
        vf = f"select={select},showinfo,{scale},format={'gray' if gray else 'yuvj420p'}"
        codec = (
            ["-f", "rawvideo"]
            if gray
            else ["-c:v", "mjpeg", "-q:v", "3", "-flags", "+bitexact", "-f", "image2pipe"]
        )
        data, log = bounded(
            [
                "ffmpeg",
                "-nostdin",
                "-hide_banner",
                "-nostats",
                "-xerror",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "matroska,webm",
                "-copyts",
                "-threads",
                "2",
                "-filter_threads",
                "1",
                "-i",
                str(self.path.resolve()),
                "-map",
                "0:v:0",
                "-map_metadata",
                "-1",
                "-an",
                "-vf",
                vf,
                "-fps_mode",
                "passthrough",
                "-frames:v",
                str(len(wanted) + 1),
                "-threads",
                "1",
                *codec,
                "pipe:1",
            ],
            timeout=60,
            output_limit=len(wanted) * (WIDTH * HEIGHT if gray else JPEG_LIMIT),
            error_limit=2_000_000,
        )
        self.check()
        lines = re.findall(rb"\bpts_time:([0-9.]+)\s+[^\r\n]*?\bs:(\d+)x(\d+)\b", log)
        decoded = tuple((round(Decimal(t.decode()) * 1000), int(w), int(h)) for t, w, h in lines)
        if decoded != tuple((t, *DISPLAY) for t in wanted):
            raise ValueError("unexpected decoded image geometry or clock")
        return data

    def qualities(self, wanted: tuple[int, ...]) -> dict[int, Quality]:
        # Limit peak output even for several disjoint windows.
        size = WIDTH * HEIGHT
        result: dict[int, Quality] = {}
        if len(wanted) > 12 * 62 or wanted != tuple(sorted(set(wanted))):
            raise ValueError("invalid sample set")
        for start in range(0, len(wanted), 180):
            batch = wanted[start : start + 180]
            data = self._extract(batch, (WIDTH, HEIGHT), gray=True)
            if len(data) != len(batch) * size:
                raise ValueError("missing grayscale image")
            for n, t in enumerate(batch):
                result[t] = measure(t, data[n * size : (n + 1) * size])
        return result

    def jpegs(self, wanted: tuple[int, ...], size: tuple[int, int]) -> dict[int, bytes]:
        if size not in (DISPLAY, MODEL):
            raise ValueError("unexpected image size")
        return split_jpegs(self._extract(wanted, size, gray=False), wanted, size)


def split_jpegs(raw: bytes, times: tuple[int, ...], size: tuple[int, int]) -> dict[int, bytes]:
    """Only accept a complete stream of our metadata-free baseline encodings."""
    *images, trailing = raw.split(b"\xff\xd9")
    if trailing or len(images) != len(times):
        raise ValueError("inconsistent JPEG count")
    result: dict[int, bytes] = {}
    for t, data in zip(times, images, strict=True):
        pos = data.find(b"\xff\xc0")
        if (
            not data.startswith(b"\xff\xd8")
            or len(data) + 2 > JPEG_LIMIT
            or pos < 2
            or data[pos + 4 : pos + 9] != b"\x08" + size[1].to_bytes(2) + size[0].to_bytes(2)
            or b"\xff\xda" not in data[pos + 9 :]
            or b"Exif\x00\x00" in data
        ):
            raise ValueError("unexpected JPEG encoding")
        result[t] = data + b"\xff\xd9"
    return result
