"""Compare sound intervals using two one-to-one matching definitions."""

from collections import Counter
from collections.abc import Sequence
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from .events import Row
from .kitchen_set import Mixture
from .soundbank import TAGS, Event

type Measure = Literal["iou", "collar"]
type Matrix = NDArray[np.float64]
type Count = tuple[int, int, int]
METHODS = ("direct", "dense", "learned", "union")
CELLS = 62
MS = 10000


def compatible(predicted: Event, truth: Event, measure: Measure) -> bool:
    label, a, b = predicted
    other, c, d = truth
    if label != other:
        return False
    if measure == "iou":
        return 2 * (min(b, d) - max(a, c)) >= max(b, d) - min(a, c)
    if measure != "collar":
        raise ValueError("unknown overlap measure")
    return abs(a - c) <= 200 and 5 * abs(b - d) <= max(1000, d - c)


def matching(
    predicted: Sequence[Event], references: Sequence[Event], measure: Measure
) -> dict[int, int]:
    """Return maximum-cardinality assignments from original reference to proposal indices."""
    for events in (references, predicted):
        if any(label not in TAGS or not 0 <= a < b <= MS for label, a, b in events):
            raise ValueError("invalid time or target")
    assigned: dict[int, int] = {}
    edges = [
        [j for j, ref in enumerate(references) if compatible(p, ref, measure)] for p in predicted
    ]

    def augment(i: int, seen: set[int]) -> bool:
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in assigned or augment(assigned[j], seen):
                assigned[j] = i
                return True
        return False

    for i in range(len(predicted)):
        augment(i, set())
    return dict(sorted(assigned.items()))


def proposals(scores: Matrix, *, dense: bool) -> tuple[Event, ...]:
    if scores.shape != ((CELLS if dense else 20), len(TAGS)) or not np.isfinite(scores).all():
        raise ValueError("bad class score extent")
    out: list[Event] = []
    for column, tag in enumerate(TAGS):
        for index, score in enumerate(scores[:, column]):
            if score < 0.5:
                continue
            a = index * (160 if dense else 480)
            b = (MS if index == CELLS - 1 else a + 160) if dense else min(MS, a + 975)
            if out and out[-1][0] == tag and out[-1][2] >= a:
                out[-1] = (tag, out[-1][1], b)
            else:
                out.append((tag, a, b))
    return tuple(sorted(out, key=lambda e: (e[1], e[2], e[0])))


def occupancy(events: tuple[Event, ...]) -> Matrix:
    return np.asarray(
        [
            [float(any(k == tag and a <= 80 + 160 * i < b for k, a, b in events)) for tag in TAGS]
            for i in range(CELLS)
        ],
        dtype=np.float64,
    )


def permitted(query: Mixture, candidate: Mixture) -> bool:
    return (
        query.code != candidate.code
        and query.background != candidate.background
        and set(query.groups).isdisjoint(candidate.groups)
        and set(query.ids).isdisjoint(candidate.ids)
    )


def scores(
    query: Mixture, sources: tuple[Mixture, ...], features: dict[str, Matrix]
) -> tuple[Matrix, list[str]]:
    training = [row for row in sources if row.code in features and permitted(query, row)]
    if not training:
        raise ValueError("no disjoint training examples")
    x = np.concatenate([features[row.code] for row in training], axis=0)
    y = np.concatenate([occupancy(row.events) for row in training], axis=0)
    if x.ndim != 2 or not np.isfinite(x).all() or len(x) != len(y):
        raise ValueError("invalid training matrix")
    gram = x.T @ x
    gram.flat[:: len(gram) + 1] += 2
    weight = np.linalg.solve(gram, x.T @ y)
    return features[query.code] @ weight, [row.code for row in training]


def ratio(n: int, d: int) -> float | None:
    return None if not d else round(n / d, 6)


def metrics(hits: int, predictions: int, reference: int) -> Row:
    return dict(
        tp=hits,
        fp=predictions - hits,
        fn=reference - hits,
        precision=ratio(hits, predictions),
        recall=ratio(hits, reference),
        f1=ratio(2 * hits, predictions + reference),
    )


def confidence(counts: list[Count]) -> list[float] | None:
    if not counts:
        return None
    sampled = np.random.default_rng(6026841).integers(len(counts), size=(2000, len(counts)))
    rows = np.array(counts, dtype=np.int64)[sampled].sum(axis=1)
    total = rows[:, 1] + rows[:, 2]
    if not total.all():
        return None
    return [round(float(v), 6) for v in np.quantile(2 * rows[:, 0] / total, [0.025, 0.975])]


def tally(
    rows: tuple[Mixture, ...],
    predictions: dict[str, tuple[Event, ...]],
    measure: Measure,
    baseline: dict[str, tuple[Event, ...]],
) -> Row:
    assignments: dict[str, list[list[int]]] = {}
    per_label = {tag: Counter[str]() for tag in TAGS}
    pooled: list[Count] = []
    edge: list[tuple[int, int]] = []
    lost = gained = absent = false_alarms = new_alarms = clip_hits = clip_refs = (
        clip_predictions
    ) = 0
    for row in rows:
        truth = row.events
        proposed = predictions[row.code]
        links = matching(proposed, truth, measure)
        original = baseline[row.code]
        control = matching(original, truth, measure)
        lost += len(control.keys() - links.keys())
        gained += len(links.keys() - control.keys())
        assignments[row.code] = [[j, i] for j, i in links.items()]
        pooled.append((len(links), len(proposed), len(truth)))
        for j, i in links.items():
            _, a, b = truth[j]
            _, start, end = proposed[i]
            edge.append((abs(a - start), abs(b - end)))
        for label in TAGS:
            n = sum(t == label for t, _, _ in truth)
            p = sum(t == label for t, _, _ in proposed)
            correct = sum(truth[j][0] == label for j in links)
            per_label[label].update(hits=correct, predicted=p, total=n)
            absent += int(n == 0)
            false_alarms += int(n == 0 and p > 0)
            new_alarms += int(n == 0 and p > 0 and not any(t == label for t, _, _ in original))
            clip_hits += int(n > 0 and p > 0)
            clip_predictions += int(p > 0)
            clip_refs += int(n > 0)
    summary = metrics(
        sum(h for h, _, _ in pooled), sum(p for _, p, _ in pooled), sum(n for _, _, n in pooled)
    )
    return dict(
        summary=summary,
        ci=confidence(pooled),
        per_class={
            tag: metrics(c["hits"], c["predicted"], c["total"]) for tag, c in per_label.items()
        },
        clip_only=metrics(clip_hits, clip_predictions, clip_refs),
        lost=lost,
        gained=gained,
        absent=absent,
        false_alarms=false_alarms,
        new_alarms=new_alarms,
        median_abs_ms=np.median(np.asarray(edge), axis=0).tolist() if edge else None,
        assignments=assignments,
    )
