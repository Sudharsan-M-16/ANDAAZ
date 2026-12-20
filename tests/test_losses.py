"""Keep end-to-end loss analysis honest when timing and relevance diverge."""

import json
import sys
from pathlib import Path

import pytest


def test_one_picture_must_satisfy_both_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.losses import classify

    frames = [{"at": 100, "relevant": False}, {"at": 200, "relevant": True}]
    source = dict(reference=0, prediction=1, candidates_ms=[100, 200], target_ms=[[100, 200]])
    pick = dict(
        reference=0,
        index=1,
        targets=source["target_ms"],
        at=200,
        relevant=True,
        choice="B",
        shown="pool",
        phrase_supported=True,
    )
    # The relevant photo is exactly at the exclusive end. A different photo hits the time.
    assert classify(source, frames, pick, control=False) == "no_joint_photo"
    source["target_ms"] = pick["targets"] = [[101, 200]]
    assert classify(source, frames, pick, control=False) == "no_exact_photo"
    source["target_ms"] = pick["targets"] = [[101, 201]]
    assert classify(source, frames, pick, control=False) == "useful_exact"
    suppressed = dict(pick, shown=None, phrase_supported=None)
    assert classify(source, frames, suppressed, control=False) == "caption_withheld"
    assert classify(source, frames, suppressed, control=True) == "usable_photo"
    with pytest.raises(ValueError, match="universe"):
        classify(source, frames[::-1], pick, control=False)
    with pytest.raises(ValueError, match="relevance"):
        classify(source, frames, dict(pick, relevant=False), control=False)


def test_all_actions_and_clips_remain_in_offline_recount(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product import losses

    result = losses.recount()
    assert result == json.loads(losses.REPORT.read_bytes())
    totals = result["totals"]
    assert totals["instructions"] == 41
    assert totals["visible"] == 31
    assert totals["cap"] == 27
    assert totals["any_exact"] == 14
    assert totals["jointly_possible"] == 12
    assert len({(r["recording"], r["reference"]) for r in result["cases"]}) == 41
    for arm, outcomes in totals["outcomes"].items():
        assert sum(outcomes.values()) == 41
        assert outcomes["visible_missed"] == 15
        assert outcomes["hidden_missed"] == 9
        assert sum(v for k, v in outcomes.items() if k.startswith("hidden_")) == 10
        for key, value in outcomes.items():
            assert value == sum(
                c["outcomes"][arm].get(key, 0) for c in result["recordings"].values()
            )
    monkeypatch.setattr(losses, "TRIAL", "b" * 64)
    with pytest.raises(ValueError, match="changed"):
        losses.recount()
