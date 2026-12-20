"""Image identities, abstentions and interrupted calls stay distinct."""

import json
import sys
from pathlib import Path

import pytest


def test_order_moves_every_photo_and_compares_by_source(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.ordering import agreement, align, moved

    assert moved((1, 2, 3)) == (2, 3, 1)
    assert [align(label, "pieces")["answer"] for label in "ABC"] == ["B", "C", "A"]
    previous = dict(answer="C", feature="pieces")
    assert agreement(previous, align("B", "pieces")) == ("same_photo", previous)
    assert agreement(previous, align("B", "contact")) == (
        "same_photo",
        dict(answer="C", feature="uncertain"),
    )
    for slot, reason in (("C", "same_slot"), ("A", "different_photo_and_slot")):
        assert agreement(previous, align(slot, "pieces")) == (
            reason,
            dict(answer="none", feature="uncertain"),
        )


def test_failure_cannot_earn_abstention_credit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.ordering import agreement, align, moved

    none = align("none", "uncertain")
    failed = align("unavailable", None)
    assert agreement(none, none) == ("both_abstain", none)
    assert agreement(none, align("C", "pieces")) == ("one_abstains", none)
    assert agreement(none, failed) == ("failed", failed)
    with pytest.raises(ValueError):
        align("none", "pieces")
    with pytest.raises(ValueError):
        align("Z", "uncertain")
    with pytest.raises(ValueError):
        moved((10, 20))


def test_order_preserves_registered_inputs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.ordering import locked

    spec = locked()
    assert {c["clip"] for c in spec["cases"]} == {"pasta", "eggplant", "noodles"}
    assert len({c["request"] for c in spec["cases"]}) == 17


def test_recount_binds_photos_and_denominators(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product import ordering

    report = ordering.count()
    assert report == ordering.read(ordering.RESULT)
    assert len(report["missed"]) + len(report["pairs"]) == report["references"]
    assert report["execution"]["attempts"] == 17
    for arm in ("rotated", "consistent"):
        stats = report[arm]["totals"]
        assert stats["selected"] + stats["abstained"] + stats["selection_failure"] == 17
        assert stats["matched_visible"] == 16
    changed = ordering.read(ordering.CAPTURE)
    changed["records"][1]["receipt"]["turn"]["image_sha256"].reverse()
    path = tmp_path / "misplaced.json"
    path.write_text(json.dumps(changed))
    monkeypatch.setattr(ordering, "CAPTURE", path)
    with pytest.raises(ValueError, match="displaced turn"):
        ordering.count()
