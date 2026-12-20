"""Mutations that would hide an incomplete or unverified requirement."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(ROOT), *sys.path])
    from scripts.requirements import Requirement, inventory, validate, verified_path


def test_complete_map() -> None:
    items = inventory(ROOT)
    validate(ROOT, items)
    with pytest.raises(ValueError, match="missing"):
        validate(ROOT, items[1:])
    with pytest.raises(ValueError, match="duplicate"):
        validate(ROOT, [*items, items[0]])


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("status", "PASSED", "validation error"),
        ("depends_on", ["R-MED-02"], "cycle"),
        ("depends_on", ["unknown"], "unknown"),
        ("depends_on", ["R-ALN-02"], "unresolved"),
        ("source", "n/a", "unknown"),
        ("tasks", ["missing"], "unknown"),
        ("implementation", ["unknown.py"], "invalid file"),
        ("tests", [], "lacks proof"),
        ("evidence", [], "lacks proof"),
        ("evidence", ["docs/tasks.json"], "unverified receipt"),
        ("blocker", "not ready", "inconsistent"),
    ],
)
def test_proof_required(field: str, value: object, reason: str) -> None:
    items = inventory(ROOT)
    i = next(i for i, r in enumerate(items) if r.id == "R-MED-02")
    with pytest.raises(ValueError, match=reason):
        items[i] = Requirement.model_validate({**items[i].model_dump(), field: value})
        validate(ROOT, items)


def test_proof_cannot_follow_links(tmp_path: Path) -> None:
    (tmp_path / "proof").symlink_to(ROOT / "docs/tasks.json")
    for ref in ["proof", str(ROOT / "docs/tasks.json"), "../other"]:
        with pytest.raises(ValueError, match="invalid file"):
            verified_path(tmp_path, ref)


@pytest.mark.parametrize(
    ("identifier", "key"),
    [("D26", "description"), ("TM09", "target"), ("TM24", "description"), ("TM31", "target")],
)
def test_reject_rewritten_definition(identifier: str, key: str) -> None:
    rows = inventory(ROOT)
    pos = next(i for i, r in enumerate(rows) if r.id == identifier)
    rows[pos] = rows[pos].model_copy(update={key: "Referenced matrix scenario"})
    with pytest.raises(ValueError, match="source definition"):
        validate(ROOT, rows)


def test_recovered_dependencies_and_level() -> None:
    import json

    with pytest.MonkeyPatch.context() as imports:
        imports.setattr(sys, "path", [str(ROOT), *sys.path])
        from scripts.requirements import check_source

    data = json.loads((ROOT / "docs/criteria.json").read_text())
    rows = {row.id: row for row in inventory(ROOT)}
    check_source(rows, data)
    for k, v in (("level", "manual"), ("cited_by", ["T99"]), ("constraints", ["unavailable"])):
        changed = json.loads(json.dumps(data))
        changed["items"]["TM07"][k] = v
        with pytest.raises(ValueError):
            check_source(rows, changed)
    data["dependencies"]["T14"] = ["T13"]
    with pytest.raises(ValueError, match="cycle"):
        check_source(rows, data)


def test_recovery_alone_cannot_grant_a_pass() -> None:
    rows = inventory(ROOT)
    pos = next(i for i, row in enumerate(rows) if row.id == "D39")
    rows[pos] = rows[pos].model_copy(update={"status": "VERIFIED_PASS"})
    with pytest.raises(ValueError, match="acceptance command"):
        validate(ROOT, rows)
    rows = inventory(ROOT)
    pos = next(i for i, row in enumerate(rows) if row.id == "D34")
    other = next(row for row in rows if row.id == "TM21")
    rows[pos] = rows[pos].model_copy(update={"evidence": other.evidence})
    with pytest.raises(ValueError, match="acceptance receipt"):
        validate(ROOT, rows)
