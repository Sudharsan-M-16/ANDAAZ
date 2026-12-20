"""Compare recognizers within a closed set of acoustically supported CTC strings."""

import math
from collections.abc import Sequence

from .ctc_decode import MISSING, Prefix, Step, add, decode
from .ctc_worker import BLANK
from .language import edits, normalize

WIDTH = 64
DISTANCE_COST = 0.7
TEACHER_MASS = 0.15


def paths(frames: Sequence[Step]) -> dict[Prefix, float]:
    """Retain scores for a whole beam. Blanks separate repeated token emissions."""
    active: dict[Prefix, tuple[float, float]] = {(): (0.0, MISSING)}
    for row in frames:
        blank: dict[Prefix, float] = {}
        emitting: dict[Prefix, float] = {}
        for prefix, (gap, token) in active.items():
            both = add(gap, token)
            for t, weight in row:
                if t == BLANK:
                    blank[prefix] = both + weight
                    continue
                repeats = prefix and prefix[-1] == t
                if repeats and token != MISSING:
                    emitting[prefix] = add(emitting.get(prefix, MISSING), token + weight)
                before = gap if repeats else both
                if before != MISSING:
                    key = (*prefix, t)
                    emitting[key] = add(emitting.get(key, MISSING), before + weight)
        options = {
            p: (blank.get(p, MISSING), emitting.get(p, MISSING))
            for p in blank.keys() | emitting.keys()
        }
        best = sorted(options, key=lambda p: (-add(*options[p]), p))[:WIDTH]
        active = {p: options[p] for p in best}
    return {k: add(*v) for k, v in active.items()}


def combine(options: dict[Prefix, float], vocab: list[str]) -> dict[str, float]:
    """Sum the weights of segmentations that have the same scored text."""
    groups: dict[str, float] = {}
    for ids, p in options.items():
        sentence = normalize(decode(ids, vocab))
        groups[sentence] = add(groups.get(sentence, MISSING), p)
    return groups


def choose(scores: dict[str, float], teacher: str) -> dict[str, str]:
    if not scores or not all(math.isfinite(v) for v in scores.values()):
        raise ValueError("missing or invalid speech scores")
    other = normalize(teacher)
    sorted_text = sorted(scores, key=lambda s: (-scores[s], s))
    high = scores[sorted_text[0]]
    weights = [math.exp(scores[t] - high) for t in sorted_text]
    total = math.fsum(weights)
    words = [t.split() for t in sorted_text]
    risk = [0.0] * len(words)
    for i, first in enumerate(words):
        for j in range(i):
            distance = edits(first, words[j])
            risk[i] += weights[j] * distance / total
            risk[j] += weights[i] * distance / total
    regularized = [
        (1 - TEACHER_MASS) * r + TEACHER_MASS * edits(w, other.split())
        for w, r in zip(words, risk, strict=True)
    ]

    def lowest(costs: list[float]) -> str:
        return sorted_text[min(range(len(costs)), key=costs.__getitem__)]

    return dict(
        wide=sorted_text[0],
        agreement=min(sorted_text, key=lambda s: DISTANCE_COST * edits(s, other) - scores[s]),
        risk=lowest(risk),
        risk_agreement=lowest(regularized),
    )
