"""Keep the prospective photo-only check isolated from the release pipeline."""

import json
import sys
from pathlib import Path

import pytest


def test_inventory_contract_rejects_false_or_unbounded_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.inventory_contract import parse

    assert parse('{"features":[]}').features == ()
    assert parse('{"features":["stream","mound"]}').features == ("stream", "mound")
    for raw in (
        '{"features":["uncertain"]}',
        '{"features":["stream","stream"]}',
        '{"features":["stream","pieces","foam","lid"]}',
        '{"features":["two spoons"]}',
        '{"features":[],"time":3}',
        '{"features":[],"features":["lid"]}',
        '{"features":[]} text',
        "",
        '{"features":[]}' + " " * 100000,
    ):
        with pytest.raises(ValueError):
            parse(raw)


def test_inventory_locked_image_count_and_quote_free_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.inventory import MODELS, locked
    from scripts.product.inventory_contract import QUESTION
    from scripts.product.vision import key_for

    from andaaz.proof import sha

    spec = locked()
    assert len(set(spec["photos"])) == 20 and spec["text"] == sha(QUESTION)
    assert (
        len(
            {
                key_for(name, "inventory", QUESTION, (pic,))
                for name in MODELS.values()
                for pic in (b"one", b"two")
            }
        )
        == 4
    )
    for invalid in ((), (b"a", b"b"), (b"a", b"b", b"c")):
        with pytest.raises(ValueError, match="number"):
            key_for(MODELS["4b"], "inventory", QUESTION, invalid)


def test_inventory_filter_only_suppresses_and_penalizes_losses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.inventory import compare, filter_case

    data = json.loads(Path("docs/evaluation/product/vision-results.json").read_text())
    base = data["property-4b"]["cases"]
    checked = data["property-4b-verified"]["cases"]
    no_claim = [filter_case(r, frozenset()) for r in base]
    assert all(r["shown"] is None for r in no_claim)
    assert not compare(base, checked, no_claim, 0)["eligible_for_followup"]
    assert not compare(base, checked, checked, 0)["eligible_for_followup"]
    # Test-only oracle isolates the decision gate. No result is persisted.
    ideal = [r if r["phrase_supported"] else f for r, f in zip(base, no_claim, strict=True)]
    assert compare(base, checked, ideal, 0)["eligible_for_followup"]
    assert not compare(base, checked, ideal, 1)["eligible_for_followup"]
    copy = ideal.copy()
    copy[0] = dict(copy[0], at=0)
    with pytest.raises(ValueError, match="changed"):
        compare(base, checked, copy, 0)
    assert all(filter_case(r, frozenset({"pool"}))["shown"] in (r["shown"], None) for r in base)


def test_redacted_inventory_recounts_and_rejects_displaced_photos(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product import inventory

    spec = inventory.locked()
    result = inventory.score()
    assert result == inventory.read(inventory.REPORT)
    assert len(result["arms"]) == 6
    for execution in result["execution"].values():
        assert execution["turns"] == len(spec["photos"])
    arm = "inventory-4b.json"
    captured = inventory.read(inventory.PUBLIC / arm)
    monkeypatch.setattr(inventory, "PUBLIC", tmp_path)
    records = captured["records"]
    records[0], records[1] = records[1], records[0]
    (tmp_path / arm).write_text(json.dumps(captured))
    with pytest.raises(ValueError, match="displaced"):
        inventory.recount("4b", spec)
    records[0], records[1] = records[1], records[0]
    records[0]["receipt"]["turn"]["cycles"] = 2
    (tmp_path / arm).write_text(json.dumps(captured))
    with pytest.raises(ValueError):
        inventory.recount("4b", spec)
    records[0]["receipt"]["turn"]["cycles"] = 1
    records[0]["result"] = {"features": ["unseen"]}
    (tmp_path / arm).write_text(json.dumps(captured))
    with pytest.raises(ValueError):
        inventory.recount("4b", spec)
