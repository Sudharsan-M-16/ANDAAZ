"""A bounded pixel scan for source inspection. No ingredient or action classification."""

import hashlib
import re
from pathlib import Path
from statistics import median_low
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from pydantic import Field

from andaaz.contracts import Digest, Millis, Record
from andaaz.inputs import digest
from andaaz.local import check_partition
from andaaz.subprocesses import bounded
from andaaz.windows import Window

WIDTH, HEIGHT = 144, 80
STEP = 125
BRACKET = 375
type Arm = Literal["adaptive", "detail", "activity"]
ARMS: tuple[Arm, ...] = ("adaptive", "detail", "activity")


class View(Record):
    at: Millis
    luma: int = Field(ge=0, le=255)
    detail: int = Field(ge=0, le=1020**2)
    difference: int = Field(ge=0, le=255000)
    changed: int = Field(ge=0, le=1000)
    signature: int = Field(ge=0, lt=2**64)
    checksum: Digest

    @property
    def abrupt(self) -> bool:
        return self.difference >= 35_000 and self.changed >= 650


def measure(pixels: bytes, at: int, previous: bytes | None) -> View:
    """Integer units. Difference in thousandths of a gray level, changed area in ‰."""
    n = WIDTH * HEIGHT
    if (
        at % STEP
        or (previous is None) != (at == 0)
        or len(pixels) != n
        or (previous is not None and len(previous) != n)
    ):
        raise ValueError("invalid pixel frame")
    image = np.frombuffer(pixels, dtype=np.uint8).reshape(HEIGHT, WIDTH).astype(np.int32)
    lap: NDArray[np.int32] = (
        image[:-2, 1:-1]
        + image[2:, 1:-1]
        + image[1:-1, :-2]
        + image[1:-1, 2:]
        - 4 * image[1:-1, 1:-1]
    )
    blocks: NDArray[np.int64] = image.reshape(8, 10, 9, 16).sum(axis=(1, 3), dtype=np.int64)
    bits = np.packbits(blocks[:, 1:] > blocks[:, :-1]).tobytes()
    difference = changed = 0
    if previous is not None:
        delta = np.abs(image.ravel() - np.frombuffer(previous, dtype=np.uint8))
        difference = int(delta.sum()) * 1000 // n
        changed = int(np.count_nonzero(delta >= 20)) * 1000 // n
    return View(
        at=at,
        luma=int(image.sum()) // n,
        detail=int((lap * lap).sum()) // lap.size,
        difference=difference,
        changed=changed,
        signature=int.from_bytes(bits, "big"),
        checksum=hashlib.sha256(pixels).hexdigest(),
    )


def decode(raw: bytes, log: bytes, length: int) -> tuple[View, ...]:
    if not 0 < length <= 180000:
        raise ValueError("invalid video duration")
    ticks = tuple(range(0, length, STEP))
    times = tuple(round(float(t) * 1000) for t in re.findall(rb"\bpts_time:([0-9.]+)", log))
    size = WIDTH * HEIGHT
    if times != ticks or len(raw) != size * len(ticks):
        raise ValueError("displaced or missing proxy frame")
    result: list[View] = []
    last = None
    for i, t in enumerate(times):
        data = raw[i * size : (i + 1) * size]
        result.append(measure(data, t, last))
        last = data
    return tuple(result)


def scan(path: Path, proxy: Digest, length: int) -> tuple[View, ...]:
    check_partition(proxy)
    if (
        not 0 < length <= 180000
        or path.is_symlink()
        or not path.is_file()
        or path.stat().st_size > 100_000_000
        or digest(path) != proxy
    ):
        raise ValueError("invalid proxy identity")
    count = len(range(0, length, STEP))
    vf = (
        r"select=not(mod(n\,3)),showinfo,"
        f"scale={WIDTH}:{HEIGHT}:flags=area:force_original_aspect_ratio=decrease,pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2,format=gray"
    )
    raw, log = bounded(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-nostats",
            "-protocol_whitelist",
            "file",
            "-format_whitelist",
            "matroska,webm",
            "-copyts",
            "-threads",
            "2",
            "-i",
            str(path.resolve()),
            "-map",
            "0:v:0",
            "-an",
            "-vf",
            vf,
            "-fps_mode",
            "passthrough",
            "-frames:v",
            str(count + 1),
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        timeout=90,
        output_limit=WIDTH * HEIGHT * count,
        error_limit=2_000_000,
    )
    if digest(path) != proxy:
        raise ValueError("proxy changed during scan")
    return decode(raw, log, length)


def reframe(window: Window, local: Window, views: tuple[View, ...], arm: Arm) -> tuple[int, ...]:
    """Keep local anchors. Vary only the supplemental positions within their time bins."""
    slots = window.times
    inside = {v.at: v for v in views if window.start_ms <= v.at < window.stop_ms}
    expected = tuple(range(((window.start_ms + STEP - 1) // STEP) * STEP, window.stop_ms, STEP))
    if (
        arm not in ARMS
        or local.word != window.word
        or tuple(inside) != expected
        or len(inside) != sum(window.start_ms <= v.at < window.stop_ms for v in views)
        or not set(local.times) <= set(slots) <= set(inside)
    ):
        raise ValueError("unbound temporal inventory")
    if arm == "adaptive" or not slots:
        return slots
    floor = median_low([v.detail for v in inside.values()])
    keep = list(local.times)
    for slot in slots:
        if slot in local.times:
            continue
        options = [v for v in inside.values() if min(slots, key=lambda t: abs(t - v.at)) == slot]

        def rank(v: View, anchor: int = slot) -> tuple[bool, bool, int, int, int, int]:
            usable = 30 <= v.luma <= 230 and v.detail * 2 >= floor
            distinct = all((v.signature ^ inside[k].signature).bit_count() > 5 for k in keep)
            movement = 0
            if arm == "activity":
                for t in (v.at, v.at + STEP):
                    if t in inside and t - STEP in inside and not inside[t].abrupt:
                        movement += inside[t].difference
            return usable, distinct, movement, v.detail, -abs(v.at - anchor), -v.at

        keep.append(max(options, key=rank).at)
    if len(set(keep)) != len(slots):
        raise ValueError("lost candidate")
    return tuple(sorted(keep))


def bracket(window: Window, centers: tuple[int, ...]) -> tuple[int, ...]:
    if (
        not centers
        or len(centers) > 6
        or tuple(sorted(set(centers))) != centers
        or any(t % STEP or not window.start_ms <= t < window.stop_ms for t in centers)
    ):
        raise ValueError("invalid bracket")
    return tuple(
        sorted(
            {
                point
                for t in centers
                for point in (t - BRACKET, t, t + BRACKET)
                if window.start_ms <= point < window.stop_ms
            }
        )
    )
