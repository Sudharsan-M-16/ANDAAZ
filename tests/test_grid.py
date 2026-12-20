"""Cross-operation limits and evidence drift in the offline image inventory."""

import sys
from pathlib import Path

import pytest

from andaaz.scoring import Annotation
from andaaz.windows import Window

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.grid import covered, previous
    from scripts.product.grid_score import combine, reach


def target() -> Annotation:
    return Annotation(
        quote="Add",
        start=0,
        end=100,
        visible="clear",
        targets=((0, 200), (100, 250)),
        measures=(),
        unknown=False,
    )


def test_overlapping_intervals_count_a_time_once_per_operation() -> None:
    ticks = (0, 125, 250)
    ref = target()
    expected = covered(ticks, (ref, ref))
    assert expected == [(0, 0), (0, 125), (1, 0), (1, 125)]
    rows = [dict(ref=0, at=125), dict(ref=1, at=0), dict(ref=1, at=125)]
    old = {(0, 0): False}
    result = combine(old, expected, rows, [[0, 0, True, "tool"], [1, 2, False, "unclear"]])
    assert result[0, 125] and not result[1, 125] and not result[0, 0]
    for bad in (rows[::-1], rows[:-1], rows * 2):
        with pytest.raises(ValueError):
            combine(old, expected, bad, [])
    with pytest.raises(ValueError, match="crosses"):
        combine(old, expected, rows, [[0, 2, True, "mixed"]])
    with pytest.raises(ValueError, match="missing"):
        combine(old, expected, rows, [[0, 0, True, "partial"]])
    with pytest.raises(ValueError, match="previous"):
        combine({(2, 0): True}, expected, rows, [])


def test_full_grid_success_does_not_imply_window_or_control_success() -> None:
    w = Window(word=0, start_ms=125, stop_ms=400, times=(250,), outside_line=())
    ref = target()
    full = {(0, 0): True, (0, 125): False}
    row = reach(0, ref, w, (0, 125, 250), full)
    assert row["cause"] == "window" and row["relevant"] == [0] and row["within"] == 1
    assert not row["available"]
    assert reach(0, ref, w, (125, 250), full)["cause"] == "no_relevant_image"
    assert reach(0, ref, w, (250,), full)["cause"] == "no_tick"
    full[0, 125] = True
    assert reach(0, ref, w, (0, 125, 250), full)["available"] == [125]
    with pytest.raises(ValueError, match="visual"):
        reach(0, ref.model_copy(update={"targets": ()}), w, (0, 125, 250), full)


def test_unregistered_sources_are_refused_before_io() -> None:
    with pytest.raises(ValueError, match="only registered"):
        previous("outside")
