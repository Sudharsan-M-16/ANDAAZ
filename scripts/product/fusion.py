"""Group-disjoint timing and sensor comparison. This module cannot publish a choice."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scripts.rc2.media import DEV

type Array = NDArray[np.float64]
type Fold = dict[str, tuple[Array, Array]]


@dataclass(frozen=True)
class Cue:
    times: tuple[int, ...]
    midpoint: float
    votes: tuple[int, ...]
    excluded: bool


def scale(values: Sequence[float]) -> Array:
    a = np.asarray(values, dtype=np.float64)
    if a.shape != (6,) or not np.isfinite(a).all():
        raise ValueError("six finite observations required")
    delta = float(np.ptp(a))
    return (a - a.min()) / delta if delta else np.zeros_like(a)


def signal(samples: NDArray[np.float32], times: tuple[int, ...]) -> Array:
    """A clipped 500 ms neighborhood. Zero flux if less than two frames."""
    if samples.ndim != 1 or not np.isfinite(samples).all() or tuple(sorted(set(times))) != times:
        raise ValueError("invalid audio or clock")
    energy: list[float] = []
    flux: list[float] = []
    window = np.hanning(320)
    for t in times:
        if type(t) is not int or not 0 <= 16 * t < len(samples):
            raise ValueError("outside audio")
        part = samples[max(0, 16 * t - 4000) : 16 * t + 4000].astype(np.float64)
        energy.append(float(np.log(1e-12 + np.mean(part**2))))
        if len(part) < 480:
            flux.append(0.0)
            continue
        frames = np.lib.stride_tricks.sliding_window_view(part, 320)[::160]
        magnitude = np.abs(np.fft.rfft(frames * window, axis=1))
        flux.append(float(np.maximum(0, np.diff(magnitude, axis=0)).sum(axis=1).max()))
    return np.column_stack((scale(energy), scale(flux)))


@dataclass(frozen=True)
class Ranker:
    coefficients: Array
    intercept: float

    def __call__(self, x: Array) -> Array:
        if x.ndim != 2 or x.shape[1] != self.coefficients.size or not np.isfinite(x).all():
            raise ValueError("invalid prediction features")
        return np.round(x @ self.coefficients + self.intercept, 6)


def fit(test: str, training: Fold) -> Ranker:
    if test not in DEV or set(training) != set(DEV) - {test}:
        raise ValueError("each fold must omit the entire test recording")
    for x, y in training.values():
        if (
            x.ndim != 2
            or not x.size
            or len(x) % 6
            or y.shape != (len(x),)
            or not np.isfinite(x).all()
            or not np.isin(y, [0, 1]).all()
        ):
            raise ValueError("invalid training features or labels")
    x = np.vstack([training[name][0] for name in DEV if name != test])
    y = np.concatenate([training[name][1] for name in DEV if name != test])
    mean = x.mean(axis=0)
    centered = x - mean
    coef = np.linalg.solve(centered.T @ centered + np.eye(x.shape[1]), centered.T @ (y - y.mean()))
    return Ranker(coef, float(y.mean() - mean @ coef))


def select(cue: Cue, scores: Array, minimum: int) -> int | None:
    times = cue.times
    if (
        len(times) != 6
        or len(cue.votes) != 6
        or any(type(v) is not int or v < 0 or v > 4 for v in cue.votes)
        or tuple(sorted(set(times))) != times
        or scores.shape != (6,)
        or not np.isfinite(scores).all()
        or type(minimum) is not int
        or minimum not in (1, 2)
    ):
        raise ValueError("invalid candidate inventory")
    choices = [i for i, support in enumerate(cue.votes) if support >= minimum]
    if cue.excluded or not choices:
        return None
    i = min(
        choices, key=lambda k: (-round(float(scores[k]), 6), abs(times[k] - cue.midpoint), times[k])
    )
    return times[i]


def describe(
    times: tuple[int, ...],
    midpoint: float,
    utterance: tuple[int, int],
    excluded: bool,
    wave: NDArray[np.float32],
    prior: int | None,
    visibility: tuple[str, ...],
    brackets: tuple[str, ...],
    activity: int | None,
    action: Sequence[float],
    sentence: Sequence[float],
) -> tuple[Cue, Array]:
    if (
        (prior is not None and prior not in times)
        or (
            activity is not None
            and (type(activity) is not int or not 0 <= activity * 16 < len(wave))
        )
        or not utterance[0] <= midpoint < utterance[1]
        or set(visibility) - {"direct", "clue", "missing"}
        or set(brackets) - {"motion", "still", "left", "right", "absent"}
    ):
        raise ValueError("inconsistent clock or response")
    features: list[list[float]] = []
    votes: list[int] = []
    for t, v, b in zip(times, visibility, brackets, strict=True):
        distance = abs(t - midpoint)
        votes.append(
            sum(
                [
                    prior == t,
                    v == "direct",
                    b in ("motion", "still"),
                    activity is not None and abs(t - activity) <= 250,
                ]
            )
        )
        features.append(
            [
                max(-1.0, min(1.0, (t - midpoint) / 4000)),
                math.exp(-distance / 500),
                math.exp(-distance / 2000),
                utterance[0] <= t < utterance[1],
                t == prior,
                v == "direct",
                v == "clue",
                b == "motion",
                b == "still",
                b in ("left", "right"),
                math.exp(-abs(t - activity) / 500) if activity is not None else 0.0,
            ]
        )
    x = np.column_stack(
        (
            np.asarray(features, dtype=np.float64),
            scale(action),
            scale(sentence),
            signal(wave, times),
        )
    )
    return Cue(times, midpoint, tuple(votes), excluded), x
