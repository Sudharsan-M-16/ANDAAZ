"""Offline duration decoding with nested, source-disjoint calibration on synthetic mixtures."""

import math
from collections.abc import Sequence
from fractions import Fraction
from itertools import product

import numpy as np

from . import kitchen_events as metric
from .events import Row
from .kitchen_events import Matrix
from .kitchen_set import Mixture
from .soundbank import TAGS, Event

type Setting = tuple[float, float]
type Timeline = tuple[Event, ...]
type Table = dict[str, Timeline]
type Cell = tuple[float, ...]
type Fold = frozenset[int]
type Counts = list[list[int]]
FIXED = (0.35, 0.4)
GRID = tuple(product((0.5, 0.4, 0.3, 0.225, 0.15), (1.0, 0.4, 0.1)))
N_BANDS = 24
STEPS = 100
SCALE = 1_000_000


def decode(values: Cell, setting: Setting) -> tuple[tuple[int, int], ...]:
    """Optimal disjoint runs under a linear occupancy score and a fixed cost per start."""
    if not values or not all(map(math.isfinite, values)):
        raise ValueError("invalid cell scores")
    threshold, cost = (round(x * SCALE) for x in setting)
    active = -cost
    start = 0
    best = 0
    runs: list[tuple[int, int]] = []
    past: list[int] = []
    for index, value in enumerate(values):
        if best - cost > active:
            start = index
            active = best - cost
        active += round(value * SCALE) - threshold
        # Each prefix remembers the last chosen run or the earlier path if tied.
        if active > best:
            best = active
            runs.append((start, index + 1))
        past.append(len(runs))
    result: list[tuple[int, int]] = []
    end = len(values)
    while end and past[end - 1]:
        result.append(runs[past[end - 1] - 1])
        end = result[-1][0]
    return tuple(reversed(result))


def event_times(tag: str, values: Cell, setting: Setting, step: int) -> Timeline:
    if tag not in TAGS or (len(values), step) not in ((metric.CELLS, 160), (STEPS, 100)):
        raise ValueError("unknown clock or class")
    return tuple(
        (tag, a * step, metric.MS if b == len(values) else b * step)
        for a, b in decode(values, setting)
    )


def projection() -> Matrix:
    return np.random.default_rng(6026841).normal(0, 1 / 16, size=(1024, 256))


def spectra(pcm: bytes) -> Matrix:
    if len(pcm) != 320000:
        raise ValueError("expect ten seconds of 16 kHz mono PCM")
    waveform = np.frombuffer(pcm, dtype="<i2").astype(np.float64) / 32768
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(waveform, 96), 512)[::320]
    power = np.abs(np.fft.rfft(frames * np.hanning(512), axis=1)) ** 2
    edges = 700 * np.expm1(np.linspace(0, math.log1p(8000 / 700), N_BANDS + 1))
    bands = np.searchsorted(edges[1:-1], np.fft.rfftfreq(512, 1 / 16000), side="right")
    energy = power @ np.eye(N_BANDS)[bands]
    logs = np.log(np.maximum(energy, 1e-10))
    level = logs.reshape(STEPS, 5, N_BANDS).mean(axis=1)
    relative = level - np.median(level, axis=0)
    flux = np.maximum(np.diff(logs, axis=0, prepend=logs[:1]), 0)
    attack = flux.reshape(STEPS, 5, N_BANDS).max(axis=1)
    return np.column_stack((level, relative, attack)) / (10 * math.sqrt(N_BANDS))


def features(pcm: bytes, design: Matrix, mapping: Matrix) -> Matrix:
    if design.shape != (metric.CELLS, 1035) or not np.isfinite(design).all():
        raise ValueError("invalid dense inputs")
    data = np.column_stack((design[:, :1024] @ mapping, design[:, 1024:-1]))
    index = np.clip((50 + 100 * np.arange(STEPS) - 80) / 160, 0, metric.CELLS - 1)
    low = index.astype(np.intp)
    high = np.minimum(low + 1, metric.CELLS - 1)
    weight = (index - low)[:, None]
    return np.column_stack(
        ((1 - weight) * data[low] + weight * data[high], spectra(pcm), np.ones(STEPS))
    )


def exclusions(rows: tuple[Mixture, ...]) -> tuple[Fold, ...]:
    return tuple(
        frozenset(j for j, candidate in enumerate(rows) if metric.permitted(query, candidate))
        for query in rows
    )


def labels(events: Timeline) -> Matrix:
    y = np.zeros((STEPS, len(TAGS)))
    times = 50 + 100 * np.arange(STEPS)
    for tag, a, b in events:
        y[(a <= times) & (times < b), TAGS.index(tag)] = 1
    return y


def fit(training: Fold, terms: list[Matrix]) -> Matrix:
    if not training:
        raise ValueError("no disjoint inner training set")
    # Never include a query's contribution and then subtract it.
    normal = np.zeros_like(terms[0])
    for i in sorted(training):
        normal += terms[i]
    gram = normal[:, : -len(TAGS)]
    gram.flat[:: len(gram) + 1] += 2
    return np.linalg.solve(gram, normal[:, -len(TAGS) :])


def runs(scores: Matrix, settings: Sequence[Setting], step: int = 100) -> Timeline:
    found: list[Event] = []
    for i, (tag, setting) in enumerate(zip(TAGS, settings, strict=True)):
        found.extend(event_times(tag, tuple(scores[:, i].tolist()), setting, step))
    return tuple(sorted(found, key=lambda e: (e[1], e[2], e[0])))


def calibrate(counts: Counts, scores: Matrix, truth: Timeline) -> None:
    for j, tag in enumerate(TAGS):
        ref = tuple(e for e in truth if e[0] == tag)
        values: Cell = tuple(scores[:, j].tolist())
        for k, setting in enumerate(GRID):
            pred = event_times(tag, values, setting, 100)
            row = counts[j * len(GRID) + k]
            row[0] += len(metric.matching(pred, ref, "iou")) if pred and ref else 0
            row[1] += len(pred)
            row[2] += len(ref)


def choose(counts: Counts) -> tuple[list[Setting], Row]:
    picked: list[Setting] = []
    report: Row = {}
    for i, tag in enumerate(TAGS):
        block = counts[i * len(GRID) : (i + 1) * len(GRID)]
        k = max(range(len(GRID)), key=lambda k: Fraction(2 * block[k][0], sum(block[k][1:]) or 1))
        threshold, cost = GRID[k]
        picked.append(GRID[k])
        report[tag] = dict(threshold=threshold, cost=cost, counts=block)
    return picked, report


def predict(rows: tuple[Mixture, ...], data: dict[str, Matrix]) -> tuple[dict[str, Table], Row]:
    if len({r.code for r in rows}) != len(rows) or not rows:
        raise ValueError("need distinct recordings")
    x = [data[row.code] for row in rows]
    if any(m.ndim != 2 or len(m) != STEPS or not np.isfinite(m).all() for m in x):
        raise ValueError("bad design")
    terms = [m.T @ np.column_stack((m, labels(row.events))) for row, m in zip(rows, x, strict=True)]
    folds = exclusions(rows)
    totals = [[[0, 0, 0] for _ in range(len(TAGS) * len(GRID))] for _ in rows]
    # Both directions of a pair have the same training set. Reuse their solve.
    pairs: dict[Fold, list[tuple[int, int]]] = {}
    for i, fold in enumerate(folds):
        for j in sorted(fold):
            pairs.setdefault(fold & folds[j], []).append((i, j))
    for training, queries in pairs.items():
        w = fit(training, terms)
        for i, j in queries:
            calibrate(totals[i], x[j] @ w, rows[j].events)
    predictions: dict[str, Table] = {"fixed": {}, "primary": {}}
    details: Row = {}
    for i, query in enumerate(rows):
        output = x[i] @ fit(folds[i], terms)
        settings, summary = choose(totals[i])
        predictions["fixed"][query.code] = runs(output, [FIXED] * len(TAGS))
        predictions["primary"][query.code] = runs(output, settings)
        details[query.code] = dict(
            training=[rows[k].code for k in sorted(folds[i])], settings=summary
        )
    return predictions, details
