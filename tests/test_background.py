"""Reference sentences and indexed speech remain separate from evaluation labels."""

import sys
from pathlib import Path

import numpy as np
import pytest

from andaaz.meaning import DIM, Matrix

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.background import LANGS, Background, partition, script, threshold


def vectors(n: int, seed: int = 42) -> Matrix:
    data = np.random.default_rng(seed).normal(size=(n, DIM)).astype(np.float32)
    return data / np.linalg.norm(data, axis=1, keepdims=True)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("milk", "en"),
        ("தண்ணீர்", "ta"),
        ("नमक", "hi"),
        ("paal", "en"),
        ("a க", "en"),
        ("two கரண்டி நெய்", "ta"),
        ("?!", "en"),
    ],
)
def test_alphabet_uses_text_only(text: str, expected: str) -> None:
    assert script(text) == expected


def test_split_pairs_before_dropping_overlap() -> None:
    source = {lang: {str(i): lang + str(i) for i in range(11)} for lang in LANGS}
    del source["hi"]["9"]
    source["en"]["1"] = "repeated"
    source["hi"]["2"] = " repeated "
    source["ta"]["4"] = "Cook"
    fit, cal = partition(source, ["cook"])
    assert fit == ["0", "6", "8"]
    assert cal == ["3", "5", "7", "10"]
    assert not set(fit) & set(cal)
    with pytest.raises(ValueError):
        partition(source, list(source["ta"].values()))


def test_percentile_uses_nearest_rank() -> None:
    assert threshold(np.arange(20, dtype=np.float64)) == 18
    assert threshold(np.arange(21, dtype=np.float64)) == 19
    for seq in ([], [np.nan, 0.1], [np.inf]):
        with pytest.raises(ValueError):
            threshold(np.array(seq, dtype=np.float64))


def fixture() -> Background:
    fit = {k: vectors(10, i) for i, k in enumerate(LANGS)}
    cal = {k: vectors(10, 20 + i) for i, k in enumerate(LANGS)}
    return Background(["line", "line", "நெய்"], [vectors(1), vectors(1), vectors(1, 65)], fit, cal)


def test_one_line_one_rank_stable_tie_and_strict_decline() -> None:
    obj = fixture()
    result = obj.search("line", vectors(1), [])
    assert result["centered"] == [0, 1, 2]
    assert result["background"] == result["selective"] == [0, 1, 2]
    assert obj.search("line", vectors(1), [2, 0]) == {k: [2, 0] for k in result}
    obj.cutoffs["en"] = float(obj.score("en", vectors(1))[1].max())
    assert obj.search("line", vectors(1), [])["selective"] == []
    invalid: tuple[list[int], ...] = ([0, 0], [3], [False])
    for bad in invalid:
        with pytest.raises(ValueError):
            obj.search("line", vectors(1), bad)
    with pytest.raises(ValueError):
        obj.search("line", vectors(2), [])


def test_degenerate_and_mismatched_inputs_stop() -> None:
    fit = {k: vectors(8, i) for i, k in enumerate(LANGS)}
    cal = {k: vectors(10, 20 + i) for i, k in enumerate(LANGS)}
    for group in ([], [vectors(1)], [vectors(13), vectors(1)]):
        with pytest.raises(ValueError):
            Background(["a", "b"], group, fit, cal)
    with pytest.raises(ValueError):
        Background(["a"], [vectors(1)], {}, cal)
    with pytest.raises(ValueError):
        Background(["a"], [vectors(1)], {k: np.repeat(vectors(1), 6, axis=0) for k in LANGS}, cal)
