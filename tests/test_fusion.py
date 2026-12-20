"""Temporal fusion tests use small arrays only. No operator or kitchen evidence."""

import sys
from pathlib import Path

import numpy as np
import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.fusion import Cue, fit, scale, select, signal

TIMES = (0, 250, 500, 750, 1000, 1250)


def test_affine_scaling_constant_rejection_and_boundary_clock() -> None:
    assert scale([1, 2, 3, 2, 3, 1]).tolist() == [0, 0.5, 1, 0.5, 1, 0]
    assert not scale([3] * 6).any()
    for values in ([1] * 5, [1.0] * 5 + [float("nan")]):
        with pytest.raises(ValueError):
            scale(values)
    wave = np.zeros(24000, dtype=np.float32)
    empty = signal(wave, TIMES)
    assert empty.shape == (6, 2) and not empty.any()
    wave[8000:8600] = 0.5
    data = signal(wave, TIMES)
    assert np.isfinite(data).all() and data[2, 0] > 0 and data[2, 1] > 0
    assert not data[-1].any()
    with pytest.raises(ValueError):
        signal(wave, (*TIMES[1:], 1500))
    wave[0] = np.nan
    with pytest.raises(ValueError):
        signal(wave, TIMES)


def test_omitted_recording_never_reaches_fit() -> None:
    x = np.repeat(np.eye(6), 3, axis=1)
    y = np.array([1, 0, 0, 0, 0, 0], dtype=np.float64)
    rows = {"pasta": (x, y), "noodles": (x, y)}
    model = fit("eggplant", rows)
    assert model(x).argmax() == 0
    assert np.isclose(model(x).mean(), y.mean())
    with pytest.raises(ValueError):
        fit("pasta", rows)
    with pytest.raises(ValueError):
        fit("eggplant", rows | {"eggplant": (x, y)})
    with pytest.raises(ValueError):
        fit("eggplant", rows | {"pasta": (x, y + 1)})
    with pytest.raises(ValueError):
        fit("eggplant", rows | {"pasta": (x, y[:-1])})
    with pytest.raises(ValueError):
        fit("eggplant", rows | {"pasta": (x * np.nan, y)})


def test_clocks_cannot_vote_for_themselves() -> None:
    cue = Cue(TIMES, 625, (0, 2, 1, 1, 1, 1), False)
    scores = np.array([1, 0.2, 0.4, 0.4, 0.14, 0.4], dtype=np.float64)
    assert select(cue, scores, 1) == 500
    assert select(cue, scores, 2) == 250
    assert select(Cue(TIMES, 625, (0,) * 6, False), scores, 1) is None
    assert select(Cue(TIMES, 625, (4,) * 6, True), scores, 1) is None
    for bad in (scores[:-1], scores * np.nan):
        with pytest.raises(ValueError):
            select(cue, bad, 1)
    with pytest.raises(ValueError):
        select(Cue(TIMES[::-1], 625, (4,) * 6, False), scores, 1)
    with pytest.raises(ValueError):
        select(cue, scores, 0)


def test_modalities_use_the_registered_slot_and_their_own_clock() -> None:
    from scripts.product.fusion import describe

    times = (0, 250, 500, 750, 1000, 1250)
    wave = np.zeros(32000, dtype=np.float32)

    def describe_case(
        activity: int | None, excluded: bool
    ) -> tuple[Cue, np.typing.NDArray[np.float64]]:
        return describe(
            times,
            500.0,
            (250, 750),
            excluded,
            wave,
            500,
            ("clue", "direct", "direct", "missing", "missing", "clue"),
            ("still", "left", "motion", "right", "absent", "absent"),
            activity,
            [1.0] * 6,
            [0.0, 1.0, 2.0, 3.0, 4.0, 5.0],
        )

    cue, x = describe_case(750, False)
    assert cue.votes == (1, 1, 4, 1, 1, 0)
    assert x.shape[0] == 6 and not x[:, -2:].any()
    absent, silent = describe_case(None, True)
    assert absent.excluded and absent.votes == (1, 1, 3, 0, 0, 0)
    assert not silent[:, 10].any()
    assert x[3, 10] == 1 and x[2, 10] < 1 and x[2, 10] > 0
    assert np.array_equal(x[:, 3], [0, 1, 1, 0, 0, 0])
    assert (x[:, 11] == 0).all()
    assert np.array_equal(x[:, 12], np.linspace(0, 5, 6) / 5)
    with pytest.raises(ValueError):
        describe_case(-1, False)


def test_agreement_cannot_hide_a_displaced_hit_or_unmatched_pick() -> None:
    from collections import Counter

    from scripts.product.fusion_trial import passes

    totals = Counter(
        proposed=43,
        visible=31,
        hidden=10,
        extra=2,
        joint=17,
        selected=33,
        relevant=21,
        near=25,
        hidden_abstained=8,
    )
    assert passes(totals, 0)
    assert not passes(totals, 1)
    for field, replacement in (
        ("joint", 16),
        ("hidden_abstained", 7),
        ("near", 24),
        ("relevant", 20),
        ("selected", 35),
        ("extra_selected", 1),
        ("invalid_reference", 1),
        ("failed", 1),
        ("proposed", 42),
    ):
        changed = totals.copy()
        changed[field] = replacement
        assert not passes(changed, 0)


def test_different_reference_time_is_not_silently_snapped_to_the_grid() -> None:
    from scripts.product.fusion_trial import Case

    row = Case(
        4, Cue(TIMES, 500.0, (2,) * 6, False), np.ones((6, 15)), None, None, None, (True,) * 6
    )
    assert not row.targets().any()
    assert row.values(250)["extra_selected"] == 1
    assert row.values(None)["abstained"] == 1
    with pytest.raises(ValueError):
        row.values(251)
