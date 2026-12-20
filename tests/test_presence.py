"""Fixed synthetic sound fixtures for source exclusions, presence and interval tests."""

import sys
from pathlib import Path

import numpy as np
import pytest

with pytest.MonkeyPatch.context() as patch:
    patch.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product import presence as detect
    from scripts.product.kitchen_set import Mixture


def test_pooled_design_is_independent_of_order_and_preserves_transients() -> None:
    design = np.zeros((62, 1035))
    design[:, 0] = 0.6
    design[:, 1] = 0.8
    design[:, -1] = 1.0
    before = detect.pool(design)
    assert np.isfinite(before).all()
    design[0, 1024] = 1
    after = detect.pool(design)
    assert not np.allclose(before, after)
    assert np.allclose(after, detect.pool(design[::-1]))
    assert np.allclose(after, detect.pool(design.copy()))
    with pytest.raises(ValueError):
        detect.pool(design[:61])
    design[8, 0] = float("nan")
    with pytest.raises(ValueError):
        detect.pool(design)


def test_classifier_uses_only_disjoint_training_targets() -> None:
    side = np.eye(6)
    labels = np.zeros((6, 4))
    labels[:, 1] = 1
    a = detect.fit(side, labels, frozenset({2, 4}))
    assert a.shape == (6, 4)
    assert np.all(a[:, 0] == 0)
    labels[[0, 1, 3, 5], 0] = 1
    assert np.allclose(detect.fit(side, labels, frozenset({2, 4})), a)
    with pytest.raises(ValueError):
        detect.fit(side, labels, frozenset())


@pytest.mark.parametrize(
    ("counts", "expected"),
    [
        ([(0, 0, 0), (0, 1, 0)], 0),
        ([(3, 4, 4), (6, 8, 8)], 0),
        ([(0, 0, 3), (2, 3, 3), (1, 2, 3)], 1),
    ],
)
def test_threshold_selection_conservative_tie(
    counts: list[tuple[int, int, int]], expected: int
) -> None:
    assert detect.best(counts) == expected


def test_presence_can_only_remove_whole_classes() -> None:
    intervals = (("Dishes", 0, 250), ("Running_water", 350, 2000), ("Dishes", 3200, 3500))
    assert detect.filter_events(intervals, (False, True, False, False)) == (
        intervals[0],
        intervals[2],
    )
    assert detect.filter_events(intervals, (True, True, True, True)) == intervals
    assert detect.filter_events((), (True, False, False, True)) == ()
    with pytest.raises(ValueError):
        detect.filter_events(intervals, (True, False))
    with pytest.raises(ValueError):
        detect.filter_events((("Unknown", 0, 1),), (True, True, True, True))


def example(i: int) -> Mixture:
    events = (("Dishes", 1200, 1600),) if i % 2 else (("Frying", 0, 9100),)
    return Mixture(str(i), events, "x", str(i), (str(i),), (i,))


def test_all_query_neighbors_excluded_from_inner_fit_and_calibration() -> None:
    rows = (
        *(example(i) for i in range(8)),
        example(8)._replace(background="0"),
        example(9)._replace(ids=("0",)),
        example(10)._replace(groups=(0, 10)),
    )
    data = np.eye(len(rows))
    for i in range(len(rows)):
        data[i, i % 2] += 0.6
    proofs = detect.classify(rows, data)
    assert proofs["0"]["training"] == list(map(str, range(1, 8)))
    assert len(proofs["0"]["validation"]) == 7
    for i, line in enumerate(proofs["0"]["validation"], 1):
        assert line["code"] == str(i)
        assert line["training"] == [str(j) for j in range(1, 8) if i != j]
    changed = tuple(
        row if i in range(1, 8) else row._replace(events=()) for i, row in enumerate(rows)
    )
    data[8:, :] = 100
    assert detect.classify(changed, data)["0"] == proofs["0"]
    with pytest.raises(ValueError):
        detect.classify(rows[:2], data[:2])
    with pytest.raises(ValueError):
        detect.classify((rows[0], rows[0]), data[:2])


def test_no_positive_sound_presence_when_no_training_occurrences() -> None:
    rows = tuple(example(i)._replace(events=()) for i in range(6))
    proofs = detect.classify(rows, np.eye(len(rows)))
    for row in rows:
        assert not any(proofs[row.code]["primary"])
        assert not any(proofs[row.code]["fixed"])
        assert proofs[row.code]["scores"] == [0] * 4


def test_presence_and_onset_measures_are_distinct() -> None:
    from scripts.product.presence_trial import presence_score

    rows = tuple(example(i) for i in range(3))
    proofs = {
        "0": {"primary": [True, False, False, True]},
        "1": {"primary": [False, False, False, False]},
        "2": {"primary": [True, False, False, False]},
    }
    totals = presence_score(rows, proofs, "primary")
    assert totals["overall"]["tp"] == 2
    assert totals["overall"]["fp"] == 1
    assert totals["overall"]["fn"] == 1
    assert totals["class"]["Dishes"]["fn"] == 1
    assert totals["class"]["Blender"]["f1"] is None
    assert totals["class"]["Running_water"]["fp"] == 1
