"""Disjoint recording-level sound detection. No timestamps enter the classifier."""

from collections.abc import Sequence
from fractions import Fraction

import numpy as np

from .continuity import Fold, Timeline, exclusions
from .events import Row
from .kitchen_events import CELLS, Count, Matrix
from .kitchen_set import Mixture
from .soundbank import TAGS

GRID = (0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1)


def unit(group: Matrix) -> Matrix:
    length = np.linalg.norm(group)
    return group / length if length > 1e-12 else np.zeros_like(group)


def pool(design: Matrix) -> Matrix:
    if design.shape != (CELLS, 1035) or not np.isfinite(design).all():
        raise ValueError("invalid dense input")
    hidden = design[:, :1024]
    scores = design[:, 1024:-1]
    return unit(
        np.concatenate(
            (
                unit(hidden.mean(axis=0)),
                unit(hidden.std(axis=0)),
                unit(hidden.max(axis=0)),
                scores.mean(axis=0),
                scores.std(axis=0),
                scores.max(axis=0),
            )
        )
    )


def fit(kernel: Matrix, labels: Matrix, training: Fold) -> Matrix:
    """Solve in recording space, retaining scores for all validation queries."""
    if not training:
        raise ValueError("no disjoint training recordings")
    index = sorted(training)
    gram = kernel[np.ix_(index, index)]
    gram.flat[:: len(index) + 1] += 0.25
    return kernel[:, index] @ np.linalg.solve(gram, labels[index])


def best(counts: Sequence[Count]) -> int:
    def f1(i: int) -> Fraction:
        hits, predicted, total = counts[i]
        return Fraction(2 * hits, predicted + total or 1)

    return max(range(len(counts)), key=f1)


def filter_events(events: Timeline, decisions: Sequence[bool]) -> Timeline:
    keep: dict[str, bool] = dict(zip(TAGS, decisions, strict=True))
    if any(e[0] not in keep for e in events):
        raise ValueError("unknown event class")
    return tuple(e for e in events if keep[e[0]])


def calibrate(inner: Matrix, truth: Matrix) -> tuple[list[float], Row]:
    choices: list[float] = []
    report: Row = {}
    for j, tag in enumerate(TAGS):
        present = truth[:, j] == 1
        counts: list[Count] = []
        for threshold in GRID:
            accept = inner[:, j] >= threshold
            counts.append(
                (
                    int(np.count_nonzero(np.logical_and(accept, present))),
                    int(accept.sum()),
                    int(present.sum()),
                )
            )
        choices.append(GRID[best(counts)])
        report[tag] = counts
    return choices, report


def classify(rows: tuple[Mixture, ...], data: Matrix) -> Row:
    if (
        not rows
        or len(set(r.code for r in rows)) != len(rows)
        or data.ndim != 2
        or len(data) != len(rows)
        or not np.isfinite(data).all()
    ):
        raise ValueError("invalid presence inputs")
    dot = data @ data.T
    kernel = 0.1 + dot + dot**2
    target = np.asarray(
        [[any(e[0] == tag for e in r.events) for tag in TAGS] for r in rows], dtype=np.float64
    )
    folds = exclusions(rows)
    pairs: dict[Fold, list[tuple[int, int]]] = {}
    valid = np.full((len(rows), len(rows), len(TAGS)), np.nan)
    for i, group in enumerate(folds):
        for j in sorted(group):
            pairs.setdefault(group & folds[j], []).append((i, j))
    for training, queries in pairs.items():
        predicted = np.round(fit(kernel, target, training), 6)
        for i, j in queries:
            valid[i, j] = predicted[j]
    result: Row = {}
    for i, row in enumerate(rows):
        others = sorted(folds[i])
        query = np.round(fit(kernel, target, folds[i]), 6)[i, :]
        if not np.isfinite(valid[i, others]).all() or not np.isfinite(query).all():
            raise ValueError("incomplete calibration")
        selected, counts = calibrate(valid[i, others], target[others])
        result[row.code] = dict(
            scores=query.tolist(),
            fixed=(query >= 0.5).tolist(),
            primary=(query >= selected).tolist(),
            training=[rows[j].code for j in others],
            validation=[
                dict(
                    code=rows[j].code,
                    training=[rows[k].code for k in sorted(folds[i] & folds[j])],
                    scores=valid[i, j].tolist(),
                )
                for j in others
            ],
            thresholds=selected,
            counts=counts,
        )
    return result
