"""Deterministic private frame proposals. Sharpness and dHash are not semantic evidence."""

from bisect import bisect_left
from dataclasses import dataclass
from itertools import pairwise
from statistics import median
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from andaaz.v1 import CueCandidate

WIDTH, HEIGHT = 512, 288
type Visibility = Literal["OK", "LOW", "DARK"]
type Disposition = Literal["READY", "TEXT_ONLY", "FRAMES_NONE", "LOW", "ASR_UNCLEAR"]


@dataclass(frozen=True)
class Quality:
    at: int
    mean: float
    variance: float
    signature: int

    def visibility(self, floor: float) -> Visibility:
        if self.mean < 25:
            return "DARK"
        return "LOW" if self.variance < floor else "OK"


def measure(at: int, raw: bytes) -> Quality:
    """Full 512 x 288 grayscale image. Exclude the edge only from the Laplacian."""
    if len(raw) != WIDTH * HEIGHT:
        raise ValueError("incomplete frame")
    pixels = np.frombuffer(raw, dtype=np.uint8).reshape(HEIGHT, WIDTH).astype(np.int32)
    lap: NDArray[np.int32] = (
        pixels[1:-1, :-2]
        + pixels[1:-1, 2:]
        + pixels[:-2, 1:-1]
        + pixels[2:, 1:-1]
        - 4 * pixels[1:-1, 1:-1]
    )
    # Area averages across all pixels, including the uneven column at the right edge.
    strips = pixels.reshape(8, HEIGHT // 8, WIDTH).sum(axis=1)
    boundaries = np.arange(10) * WIDTH // 9
    cells = np.add.reduceat(strips, boundaries[:-1], axis=1) / np.diff(boundaries)
    signature = int.from_bytes(np.packbits(cells[:, :-1] > cells[:, 1:]).tobytes(), "big")
    return Quality(at, float(pixels.mean()), round(float(lap.var()), 6), signature)


def _check(first: int, stop: int, center: int) -> None:
    if not 0 <= first <= center < stop <= 180000 or stop - first > 15000:
        raise ValueError("invalid sampling interval")


def extended_bounds(first: int, stop: int, duration: int) -> tuple[int, int]:
    """Widen a sparse window symmetrically. Shift the excess back inside the excerpt."""
    if not 0 <= first < stop <= duration <= 180000 or stop - first > 15000:
        raise ValueError("invalid extension")
    width = min(15000, duration)
    left = max(0, min(duration - width, (first + stop - width) // 2))
    return left, left + width


def grid(ticks: tuple[int, ...], first: int, stop: int, center: int) -> tuple[int, ...]:
    """Snap the 500 ms clock and speech midpoint to actual in-window PTS, earlier on ties."""
    _check(first, stop, center)
    if ticks and (ticks[0] < 0 or ticks[-1] >= 180000 or any(a >= b for a, b in pairwise(ticks))):
        raise ValueError("invalid frame clock")
    inside = ticks[bisect_left(ticks, first) : bisect_left(ticks, stop)]
    if not inside:
        return ()

    def nearest(t: int) -> int:
        i = bisect_left(inside, t)
        return min(inside[max(i - 1, 0) : i + 1], key=lambda v: (abs(v - t), v))

    return tuple(sorted({nearest(t) for t in (*range(first, stop, 500), center)}))


def pick(
    rows: tuple[Quality, ...], first: int, stop: int, center: int
) -> tuple[tuple[Quality, Visibility], ...]:
    """Reserve the speech midpoint and prefer a distinct, usable view in each remaining bin."""
    _check(first, stop, center)
    if not rows:
        return ()
    if rows[0].at < first or rows[-1].at >= stop or any(a.at >= b.at for a, b in pairwise(rows)):
        raise ValueError("unexpected frame position")
    floor = max(40.0, median(v.variance for v in rows) / 2)
    middle = min(rows, key=lambda v: (abs(v.at - center), v.at))

    def slot(v: Quality) -> int:
        return 6 * (v.at - first) // (stop - first)

    keep = [middle]
    bins = {slot(middle)}
    for v in sorted(rows, key=lambda v: (v.visibility(floor) != "OK", -v.variance, v.at)):
        if slot(v) in bins:
            continue
        # A protected blurry image must not disqualify a sharper view of the same scene.
        if any(
            (v.signature ^ other.signature).bit_count() <= 5
            and (other.visibility(floor) == "OK" or v.visibility(floor) != "OK")
            for other in keep
        ):
            continue
        keep.append(v)
        bins.add(slot(v))
    return tuple((v, v.visibility(floor)) for v in sorted(keep, key=lambda v: v.at))


def selected(cue: CueCandidate) -> tuple[Disposition, tuple[str, ...]]:
    """The only labels eligible for a later selector. No frame is a verified observation."""
    if not cue.needs_visual:
        return "TEXT_ONLY", ()
    if cue.asr_low_confidence:
        return "ASR_UNCLEAR", ()
    if not cue.candidate_frames:
        return "FRAMES_NONE", ()
    labels = tuple(f.frame_id for f in cue.candidate_frames if f.visibility_hint == "OK")
    return ("READY", labels) if labels else ("LOW", ())
