"""No network, soundbank, recognizer or evaluation recordings required."""

import sys
from itertools import product
from pathlib import Path

import numpy as np
import pytest

with pytest.MonkeyPatch.context() as patch:
    patch.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product import continuity as seq
    from scripts.product.kitchen_set import Mixture


def test_path_is_optimal_including_first_last_and_singleton_cells() -> None:
    for values in product((0.0, 0.3, 0.9), repeat=4):

        def benefit(bits: tuple[int, ...], scores: tuple[float, ...] = values) -> float:
            return sum((s - 0.4) * p for s, p in zip(scores, bits, strict=True)) - 0.3 * sum(
                p and (i == 0 or not bits[i - 1]) for i, p in enumerate(bits)
            )

        path = seq.decode(values, (0.4, 0.3))
        bits = tuple(int(any(a <= i < b for a, b in path)) for i in range(4))
        assert benefit(bits) == pytest.approx(max(benefit(p) for p in product((0, 1), repeat=4)))
    assert seq.decode((0.8, 0.2, 0.9, 0.9), (0.4, 0.3)) == ((0, 4),)
    assert seq.decode((0.8, 0, 0.9, 0.9), (0.4, 0.3)) == ((0, 1), (2, 4))
    assert seq.decode((0.5,), (0.25, 0.25)) == ()
    assert seq.event_times("Frying", (1.0,) * 62, (0.35, 0.4), 160) == (("Frying", 0, 10000),)
    assert seq.event_times("Dishes", (0.0,) * 99 + (1.0,), (0.35, 0.4), 100) == (
        ("Dishes", 9900, 10000),
    )


@pytest.mark.parametrize("invalid", [(), (float("inf"),), (float("nan"),)])
def test_bad_scores_never_generate_intervals(invalid: tuple[float, ...]) -> None:
    with pytest.raises(ValueError):
        seq.decode(invalid, (0.3, 0.4))


def test_unpadded_onset_localized_and_silence_finite() -> None:
    silence = seq.spectra(bytes(320000))
    assert silence.shape == (100, 72)
    assert np.isfinite(silence).all() and not np.any(silence[:, 24:])
    audio = np.zeros(160000, dtype="<i2")
    audio[32800] = 32767
    band = seq.spectra(audio.tobytes())
    assert band[:, 48:].sum(axis=1).argmax() == 20
    assert np.count_nonzero(band[:, 48:]) == 24
    hidden = np.zeros((62, 1035), np.float64)
    hidden[:, 1024] = np.arange(62)
    matrix = seq.features(audio.tobytes(), hidden, seq.projection())
    assert matrix.shape == (100, 339)
    assert tuple(matrix[[0, 1, -1], 256]) == pytest.approx((0.0, 70 / 160, 61.0))
    assert (matrix[:, -1] == 1).all()
    with pytest.raises(ValueError):
        seq.spectra(bytes(320002))


def mixture(i: int) -> Mixture:
    return Mixture(str(i), (("Dishes", 1600, 2400),), "s", str(i), (str(i),), (i,))


def test_outer_query_and_its_sources_do_not_influence_selection() -> None:
    rows = tuple(mixture(i) for i in range(7))
    rows = (
        *rows,
        mixture(7)._replace(groups=(0, 7)),
        mixture(8)._replace(background="0"),
        mixture(9)._replace(ids=("0",)),
    )
    folds = seq.exclusions(rows)
    assert folds[0] == frozenset(range(1, 7))
    assert all(i not in f and all(i in folds[j] for j in f) for i, f in enumerate(folds))
    x = {r.code: np.ones((100, 3)) for r in rows}
    for mat in x.values():
        mat[16:24, 0] = 10
    pred, info = seq.predict(rows, x)
    assert info["0"]["training"] == [str(i) for i in range(1, 7)]
    assert ("Dishes", 1600, 2400) in pred["primary"]["0"]
    assert info["0"]["settings"]["Blender"]["threshold"] == 0.5
    changed = tuple(
        r if i in folds[0] else r._replace(events=(("Frying", 0, 9000),))
        for i, r in enumerate(rows)
    )
    for j in (7, 8, 9):
        x[str(j)][:, 0] = 23
    new, details = seq.predict(changed, x)
    assert pred["primary"]["0"] == new["primary"]["0"]
    assert details["0"] == info["0"]
    with pytest.raises(ValueError, match="disjoint"):
        seq.predict(rows[:2], x)
