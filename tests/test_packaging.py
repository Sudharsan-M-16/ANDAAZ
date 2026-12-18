"""Protect original execution receipts while building a shareable copy."""

import hashlib
import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

import pytest


@pytest.fixture
def kit(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.setattr(sys, "path", ["scripts", *sys.path])
    spec = importlib.util.spec_from_file_location("build_kit", Path("scripts/build_kit.py"))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sample() -> tuple[dict[str, bytes], str]:
    content = b"test in " + b"/" + b"home/" + b"sample/work\n"
    digest = hashlib.sha256(content).hexdigest()
    receipt = f"evidence/{digest}.txt"
    ledger = b""
    previous = b""
    for status in (1, 0):
        previous = json.dumps(
            {
                "at": "2026-12-18T09:30:00+00:00",
                "command": ["make", "check"],
                "exit_code": status,
                "evidence": receipt,
                "output_sha256": digest,
                "previous_sha256": hashlib.sha256(previous).hexdigest(),
            },
            sort_keys=True,
        ).encode()
        ledger += previous + b"\n"
    return {
        "docs/execution-ledger.jsonl": ledger,
        receipt: content,
        "docs/tasks.json": receipt.encode(),
        "docs/checkpoint.md": digest[:12].encode(),
        "src/example.py": b"trace = True\n",
    }, digest


def test_redaction_keeps_the_original_and_relinks_every_derived_receipt(kit: ModuleType) -> None:
    originals, key = sample()
    result = kit.sanitize(originals)
    assert originals == sample()[0]
    assert len(result) == len(originals) + 1
    new = json.loads(result["REDACTIONS.json"])["receipt_sha256"][key]
    assert result[f"evidence/{new}.txt"] == b"test in /workspace/work\n"
    assert result["docs/checkpoint.md"] == new[:12].encode()
    assert result["docs/tasks.json"] == f"evidence/{new}.txt".encode()
    assert result["src/example.py"] == originals["src/example.py"]
    rows = [json.loads(row) for row in result["docs/execution-ledger.jsonl"].splitlines()]
    assert [r["exit_code"] for r in rows] == [1, 0]
    assert all(r["output_sha256"] == new for r in rows)
    kit.check_ledger(result)


def test_never_reseal_a_corrupt_ledger_or_changed_original(kit: ModuleType) -> None:
    originals, key = sample()
    name = "docs/execution-ledger.jsonl"
    with pytest.raises(ValueError, match="ledger"):
        kit.sanitize(
            originals | {name: originals[name].replace(b'"exit_code": 1', b'"exit_code": 0')}
        )
    with pytest.raises(ValueError, match="receipt"):
        kit.sanitize(originals | {f"evidence/{key}.txt": b"new data"})
    with pytest.raises(ValueError, match="receipt"):
        kit.sanitize(originals | {"evidence/unregistered.txt": b"anything"})


@pytest.mark.parametrize(
    "name", ["/tmp/proof", "../proof", "a/../b", "path//b", r"folder\file", "a:stream", "./x"]
)
def test_unsafe_names_never_reach_zip(kit: ModuleType, name: str) -> None:
    with pytest.raises(ValueError, match="path"):
        kit.safe_name(name)


@pytest.mark.parametrize(
    "name",
    [
        "data/jobs/corrections.json",
        "data/raw/test.txt",
        "artifacts/review/log.txt",
        "frontend/public/secret.txt",
        ".env",
        "evals/annotations/reference.json",
        ".codex/auth.json",
        "models/m.bin",
        "evidence/secret.pem",
    ],
)
def test_unapproved_paths_fail_closed_even_if_tracked(kit: ModuleType, name: str) -> None:
    with pytest.raises(ValueError):
        kit.source_path(name)


def test_drop_symlinks_and_refuse_changed_files(kit: ModuleType, tmp_path: Path) -> None:
    file = tmp_path / "clip.webm"
    file.write_bytes(b"recording")
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    link = tmp_path / "test"
    link.symlink_to(tmp_path, target_is_directory=True)
    assert kit.checked_files(tmp_path, {"clip.webm": digest}) == {"clip.webm": b"recording"}
    with pytest.raises(ValueError, match="link"):
        kit.checked_files(tmp_path, {"test/clip.webm": digest})
    with pytest.raises(ValueError, match="digest"):
        kit.checked_files(tmp_path, {"clip.webm": "0" * 64})


def test_history_window_is_ist_and_checks_author_and_commit_times(kit: ModuleType) -> None:
    kit.check_times("2026-12-17T02:30:00+00:00 2026-12-20T18:29:59+00:00")
    for dates in (
        "2026-12-17T02:29:59+00:00 2026-12-17T06:00:00+00:00",
        "2026-12-17T02:30:00+00:00 2026-12-20T18:30:00+00:00",
    ):
        with pytest.raises(ValueError, match="window"):
            kit.check_times(dates)


def test_repeatable_archive_refuses_to_replace_a_changed_kit(
    kit: ModuleType, tmp_path: Path
) -> None:
    files = {"guide.txt": b"Example text", "screen.txt": b"Unchanged"}
    folder = tmp_path / "candidate"
    at = datetime(2026, 12, 18, 11, 15, tzinfo=UTC)
    archive = kit.bundle(files, at)
    assert archive == kit.bundle(dict(reversed(list(files.items()))), at)
    kit.export(folder, files, archive)
    kit.export(folder, files, archive)
    (folder / "guide.txt").write_bytes(b"Local edit")
    with pytest.raises(ValueError, match="Changed kit"):
        kit.export(folder, files, archive)
    assert (folder / "guide.txt").read_bytes() == b"Local edit"
    (folder / "guide.txt").write_bytes(files["guide.txt"])
    folder.with_suffix(".zip").write_bytes(b"Different archive")
    with pytest.raises(ValueError, match="archive differs"):
        kit.export(folder, files, archive)
    assert folder.with_suffix(".zip").read_bytes() == b"Different archive"


def test_local_paths_outside_receipts_stop_export(kit: ModuleType) -> None:
    files, key = sample()
    with pytest.raises(ValueError, match="Unsafe"):
        kit.sanitize(files | {"docs/new-notes.md": files[f"evidence/{key}.txt"]})
