"""Tamper with the task side of the offline requirements map."""

import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(ROOT), *sys.path])
    from scripts.product.traceability import audit, coverage, route, task_receipt
    from scripts.requirements import inventory


def test_real_source_groups_and_verified_tasks() -> None:
    report = audit(ROOT)
    assert "Original groups 12/12" in report
    assert "original requirements 68" in report
    assert "dependency" in report
    assert "report only" in report
    assert str(ROOT) not in report


def test_separate_original_groups_from_extensions_and_scenarios() -> None:
    rows = inventory(ROOT)
    first = rows[0]
    assert first.id == "R-MED-01"
    assert sum(len(g) for g in coverage(rows).values()) == 68
    for bad in (
        rows[1:],
        [*rows, first],
        [first.model_copy(update={"source": "other"}), *rows[1:]],
    ):
        with pytest.raises(ValueError):
            coverage(bad)


def test_partial_row_cannot_drop_implementation_or_test_links() -> None:
    rows = inventory(ROOT)
    i = next(i for i, r in enumerate(rows) if r.id == "R-CUE-06")
    for field in ("tasks", "implementation", "tests", "evidence"):
        changed = rows.copy()
        changed[i] = rows[i].model_copy(update={field: [], "status": "PARTIAL"})
        with pytest.raises(ValueError):
            coverage(changed, strict=True)


def test_do_not_count_dependents_as_dependencies() -> None:
    graph = {
        "start": [],
        "middle": ["start"],
        "direct": ["middle"],
        "next": ["direct"],
        "isolated": [],
    }
    assert route(graph, {"direct"}) == {"middle", "start", "direct"}
    with pytest.raises(ValueError):
        route(graph, {"direct"}, strict=True)
    assert route(graph, {"next", "isolated"}, strict=True) == set(graph)
    for change in ({"bad": ["unknown"]}, {"a": ["b"], "b": ["a"]}, {"start": ["start"]}):
        with pytest.raises(ValueError):
            route(graph | change, {"direct"})
    with pytest.raises(ValueError):
        route(graph, {"unknown"})


@pytest.fixture
def receipt(tmp_path: Path) -> str:
    (tmp_path / "docs").mkdir()
    (tmp_path / "evidence").mkdir()
    data = b"synthetic proof"
    name = "evidence/" + hashlib.sha256(data).hexdigest() + ".txt"
    (tmp_path / name).write_bytes(data)
    return name


def test_documented_proof_cannot_be_confused_with_a_direct_command(
    tmp_path: Path, receipt: str
) -> None:
    doc = tmp_path / "docs" / "results.md"
    doc.write_text(f"[run](../{receipt})")
    assert task_receipt(tmp_path, receipt, {receipt: True}) == "direct"
    assert task_receipt(tmp_path, "docs/results.md", {receipt: True}) == "report"
    with pytest.raises(ValueError):
        task_receipt(tmp_path, "docs/results.md", {})


@pytest.mark.parametrize(
    "case", ["linked", "unknown", "tampered", "missing", "unrelated", "forged-path", "unregistered"]
)
def test_refuse_missing_or_swapped_receipt(tmp_path: Path, receipt: str, case: str) -> None:
    path = tmp_path / receipt
    ledger = {receipt: True}
    evidence = receipt
    if case == "linked":
        path.symlink_to(path.rename(tmp_path / "target"))
    if case == "tampered":
        path.write_bytes(b"changed")
    if case == "missing":
        path.unlink()
    if case == "unknown":
        evidence += ", docs/nothing.md"
    if case == "unrelated":
        evidence += ", ../other"
    if case == "forged-path":
        evidence = "docs/../" + evidence
    if case == "unregistered":
        ledger = {}
    with pytest.raises(ValueError):
        task_receipt(tmp_path, evidence, ledger)


def test_failed_command_or_report_alone_cannot_grant_success(tmp_path: Path, receipt: str) -> None:
    assert task_receipt(tmp_path, receipt, {receipt: False}) is None
    doc = tmp_path / "docs/results.md"
    doc.write_text(f"[run](../{receipt})")
    assert task_receipt(tmp_path, "docs/results.md", {receipt: False}) is None
    doc.write_text(f"[run](../../external/{receipt})")
    assert task_receipt(tmp_path, "docs/results.md", {receipt: True}) is None


def test_inactive_rows_stay_visible_as_gaps() -> None:
    rows = inventory(ROOT)
    idx = next(i for i, item in enumerate(rows) if item.id == "R-EVL-05")
    original = rows[idx]
    for status in ("BLOCKED", "NOT_APPLICABLE", "NOT_STARTED"):
        rows[idx] = original.model_copy(
            update={
                "status": status,
                "tasks": [],
                "implementation": [],
                "tests": [],
                "evidence": [],
            }
        )
        assert rows[idx] in coverage(rows)["EVL"]


def test_report_with_broken_directory_does_not_count(tmp_path: Path, receipt: str) -> None:
    doc = tmp_path / "docs/results.md"
    doc.write_text(f"[run](missing/../../{receipt})")
    with pytest.raises(ValueError):
        task_receipt(tmp_path, "docs/results.md", {receipt: True})


def test_no_success_from_generated_local_folders(tmp_path: Path) -> None:
    for local in ("frontend/public/lesson/ (local)", "data/processed/" + "0" * 64 + "/"):
        assert task_receipt(tmp_path, local, {}) is None


def test_current_receipt_coverage_is_not_a_pass_count() -> None:
    report = audit(ROOT)
    assert "Applicable original" in report
    assert "open dependencies" in report
    assert "All R rows" in report and "Ultimate features" in report
