"""Multiple search views per line. Only original source indexes can be returned."""

import re
from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from andaaz.meaning import Matrix, check_vectors, prompt

METHODS = ("whole", "short", "adjusted", "combined")
type Scores = NDArray[np.float64]


def pieces(text: str) -> tuple[str, ...]:
    prompt("query", text)
    spans = [text]
    for clause in re.split(r"[,.!?;:।。\uff01\uff1f،\uff0c]+", text):
        if len(clause.split()) >= 2:
            spans.append(clause.strip())
    words = list(re.finditer(r"\S+", text))
    if len(words) > 8:
        for i in [*range(0, len(words) - 7, 4), len(words) - 8]:
            spans.append(text[words[i].start() : words[i + 7].end()])
    unique = tuple(dict.fromkeys(spans))
    if len(unique) <= 12:
        return unique
    return tuple(unique[round(i * (len(unique) - 1) / 11)] for i in range(12))


def _standardize(x: Scores) -> Scores:
    sd = float(x.std())
    return (x - x.mean()) / sd if sd > 1e-12 else np.zeros_like(x)


def _order(x: Scores) -> list[int]:
    return [int(i) for i in np.argsort(-np.rint(x * 1e6), kind="stable")[:5]]


class PassageIndex:
    """Scope is chosen before computing neighbors. Each line is represented once."""

    def __init__(self, original: Matrix, groups: Sequence[Matrix]) -> None:
        check_vectors(original)
        n = len(groups)
        if len(original) != n or any(not 1 <= len(g) <= 12 for g in groups):
            raise ValueError("expected one to twelve representations per line")
        for group in groups:
            check_vectors(group)
        lengths = [len(g) for g in groups]
        self._start = np.cumsum([0, *lengths[:-1]], dtype=np.int64)
        self._original = original.copy()
        self._spans = np.vstack(groups)
        self._common = np.zeros(len(self._spans), dtype=np.float64)
        k = min(5, n - 1)
        if k:
            whole = self._spans[self._start]
            source = np.repeat(np.arange(n), lengths)
            # Bound scratch memory even on a large shelf.
            for first in range(0, len(source), 128):
                block = slice(first, first + 128)
                scores: Scores = np.einsum("ij,kj->ik", self._spans[block], whole, dtype=np.float64)
                scores[np.arange(len(scores)), source[block]] = -np.inf
                top = np.partition(scores, -k, axis=1)[:, -k:]
                self._common[block] = 0.5 * top.mean(axis=1)

    def search(self, query: Matrix) -> dict[str, list[int]]:
        check_vectors(query)
        if len(query) != 1:
            raise ValueError("one search required")
        old: Scores = np.einsum("ij,j->i", self._original, query[0], dtype=np.float64)
        scores: Scores = np.einsum("ij,j->i", self._spans, query[0], dtype=np.float64)
        whole = scores[self._start]
        short = np.maximum.reduceat(scores, self._start)
        adjusted = np.maximum.reduceat(scores - self._common, self._start)
        combined = (_standardize(old) + _standardize(whole) + _standardize(adjusted)) / 3
        return {
            name: _order(values)
            for name, values in zip(METHODS, (whole, short, adjusted, combined), strict=True)
        }
