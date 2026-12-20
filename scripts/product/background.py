"""Offline experiment using script-specific backgrounds, never the kitchen targets."""

import math
import unicodedata
from collections import Counter

import numpy as np
from numpy.typing import NDArray

from andaaz.meaning import Matrix, check_vectors, ordered

LANGS = ("en", "ta", "hi")
ARMS = ("centered", "background", "selective")
type Values = NDArray[np.float64]


def script(text: str) -> str:
    counts: Counter[str] = Counter()
    for char in text:
        if char.isalpha():
            counts[unicodedata.name(char, "").partition(" ")[0]] += 1
    return LANGS[int(np.argmax([counts[name] for name in ("LATIN", "TAMIL", "DEVANAGARI")]))]


def partition(clean: dict[str, dict[str, str]], kitchen: list[str]) -> tuple[list[str], list[str]]:
    ids = sorted(clean["en"].keys() & clean["hi"].keys() & clean["ta"].keys(), key=int)

    def key(text: str) -> str:
        return " ".join(unicodedata.normalize("NFC", text).casefold().split())

    def forms(i: str) -> set[str]:
        return {key(clean[k][i]) for k in LANGS}

    by_half = [{v for i in half for v in forms(i)} for half in (ids[::2], ids[1::2])]
    omit = (by_half[0] & by_half[1]) | {key(t) for t in kitchen}
    fit = [i for i in ids[::2] if forms(i).isdisjoint(omit)]
    cal = [i for i in ids[1::2] if forms(i).isdisjoint(omit)]
    if min(len(fit), len(cal)) < 2:
        raise ValueError("missing disjoint reference examples")
    return fit, cal


def threshold(scores: Values) -> float:
    if scores.ndim != 1 or not scores.size or not np.isfinite(scores).all():
        raise ValueError("invalid background scores")
    return float(np.sort(scores)[math.ceil(0.95 * len(scores)) - 1])


def residual(x: Matrix, mean: Values) -> Values:
    check_vectors(x)
    delta = x - mean
    norms = np.linalg.norm(delta, axis=1, keepdims=True)
    if np.any(norms < 1e-12):
        raise ValueError("zero residual")
    return delta / norms


class Background:
    """One index for a selected scope with one answer per source line."""

    def __init__(
        self, lines: list[str], views: list[Matrix], fit: dict[str, Matrix], cal: dict[str, Matrix]
    ) -> None:
        if (
            not lines
            or len(lines) != len(views)
            or any(not 1 <= len(v) <= 12 for v in views)
            or set(fit) != set(LANGS)
            or set(cal) != set(LANGS)
        ):
            raise ValueError("missing source or reference data")
        self.size = len(lines)
        self.means: dict[str, Values] = {}
        for lang in LANGS:
            check_vectors(fit[lang])
            self.means[lang] = fit[lang].mean(axis=0, dtype=np.float64)
        self.starts = np.cumsum([0, *[len(v) for v in views[:-1]]], dtype=np.int64)
        self.views = np.vstack(
            [residual(v, self.means[script(line)]) for line, v in zip(lines, views, strict=True)]
        )
        self.average: dict[str, Values] = {}
        self.scale: dict[str, Values] = {}
        self.cutoffs: dict[str, float] = {}
        for lang in LANGS:
            sample = self._maxima(lang, fit[lang])
            self.average[lang] = sample.mean(axis=0)
            variance = sample.var(axis=0)
            sigma = np.sqrt((variance + variance.mean()) / 2)
            if np.any(sigma < 1e-12):
                raise ValueError("degenerate reference")
            self.scale[lang] = sigma
            _, standard = self.score(lang, cal[lang])
            self.cutoffs[lang] = threshold(standard.max(axis=1))

    def _maxima(self, lang: str, q: Matrix) -> Values:
        sims = residual(q, self.means[lang]) @ self.views.T
        return np.maximum.reduceat(sims, self.starts, axis=1)

    def score(self, lang: str, q: Matrix) -> tuple[Values, Values]:
        raw = self._maxima(lang, q)
        return np.round(raw, 6), np.round((raw - self.average[lang]) / self.scale[lang], 6)

    def search(self, text: str, q: Matrix, retained: list[int]) -> dict[str, list[int]]:
        check_vectors(q)
        if len(q) != 1 or ordered(retained, (), self.size) != retained:
            raise ValueError("invalid query or original ranking")
        if retained:
            return {key: retained.copy() for key in ARMS}
        lang = script(text)
        raw, norm = self.score(lang, q)
        first = [int(i) for i in np.argsort(-raw[0], kind="stable")[:5]]
        second = [int(i) for i in np.argsort(-norm[0], kind="stable")[:5]]
        return dict(
            centered=first,
            background=second,
            selective=second if norm.max() > self.cutoffs[lang] else [],
        )
