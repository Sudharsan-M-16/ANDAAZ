"""Candidate availability is a per-operation upper bound on selection."""

import sys
from pathlib import Path

import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.event_score import INVENTORY, REVIEW, SCORES, evidence, recount
    from scripts.product.events import OUT, sample
    from scripts.product.ordering import read
    from scripts.product.sheets import pixels


def test_locked_recount_and_per_case_preservation() -> None:
    results = recount()
    assert results == read(SCORES)
    for arms in results["recordings"].values():
        for key in ("fixed6", "adaptive6"):
            assert not arms[key]["lost_vs_local3"]
            assert set(arms["local3"]["hits"]) <= set(arms[key]["hits"])
    totals = results["totals"]
    assert totals["adaptive6"]["exact_and_relevant"] < totals["adaptive6"]["exact"]
    assert totals["adaptive6"]["exact_and_relevant"] > totals["local3"]["exact_and_relevant"]
    assert totals["adaptive6"]["visible"] + totals["adaptive6"]["hidden"] == 41


def test_review_cannot_invent_skip_shift_or_regrade() -> None:
    k = "pasta"
    nav = read(OUT)["recordings"][k]["navigation"]
    rows = read(INVENTORY)["recordings"][k]
    grades = read(REVIEW)["recordings"][k]
    with pytest.raises(ValueError, match="inventory"):
        evidence(k, nav, rows[1:], grades)
    with pytest.raises(ValueError, match="incomplete"):
        evidence(k, nav, rows, grades[:-1])
    with pytest.raises(ValueError, match="review run"):
        evidence(k, nav, rows, grades[1:])
    grades[0][2] = False
    with pytest.raises(ValueError, match="conflict"):
        evidence(k, nav, rows, grades)


def test_denied_recording_never_opens() -> None:
    with pytest.raises(ValueError, match="scope"):
        sample("unregistered")
    with pytest.raises(ValueError, match="development"):
        pixels("unregistered", [0])
