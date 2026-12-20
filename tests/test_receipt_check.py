"""Verify the offline receipt scan without retaining matched output."""

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path.cwd()), str(Path("scripts").resolve()), *sys.path])
    from scripts import receipt_check


def sample(root: Path, previous: bytes, command: list[str], output: bytes) -> bytes:
    key = hashlib.sha256(output).hexdigest()
    ev = "evidence/" + key + ".txt"
    (root / ev).write_bytes(output)
    row = dict(
        command=command,
        evidence=ev,
        output_sha256=key,
        exit_code=0,
        at=datetime.now(UTC).isoformat(),
        previous_sha256=hashlib.sha256(previous).hexdigest(),
    )
    raw = json.dumps(row, sort_keys=True).encode()
    with (root / "docs/execution-ledger.jsonl").open("ab") as stream:
        stream.write(raw + b"\n")
    return raw


@pytest.fixture
def linked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, bytes]:
    for folder in ("docs", "evidence"):
        (tmp_path / folder).mkdir()
    anchor = sample(tmp_path, b"", ["make", "verify"], b"transcript: historical")
    monkeypatch.setattr(receipt_check, "HISTORY", 1)
    monkeypatch.setattr(receipt_check, "PIN", hashlib.sha256(anchor).hexdigest())
    return tmp_path, anchor


def test_chain_covers_duplicates_and_retains_review_boundary(linked: tuple[Path, bytes]) -> None:
    root, prev = linked
    row = sample(root, prev, ["make", "test"], b"ok")
    sample(root, row, ["make", "verify"], b"ok")
    assert receipt_check.audit(root) == (3, 2, 1)


@pytest.mark.parametrize(
    "case",
    [
        "private",
        "argv",
        "orphan",
        "linked",
        "rename",
        "truncated",
        "broken",
        "boundary",
        "output",
        "metadata",
    ],
)
def test_scan_rejects_unlogged_or_unsafe_bytes_without_echo(
    linked: tuple[Path, bytes],
    case: str,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, prev = linked
    command = ["make", "edition-status"] if case == "argv" else ["make", "test"]
    output = b'{"text":"sensitive"}' if case == "private" else b"ok"
    row = sample(root, b"" if case == "broken" else prev, command, output)
    evidence = root / json.loads(row)["evidence"]
    ledger = root / "docs/execution-ledger.jsonl"
    if case == "orphan":
        (root / "evidence/other.txt").write_text("sensitive")
    if case == "linked":
        evidence.symlink_to(evidence.rename(root / "elsewhere"))
    if case == "rename":
        evidence.rename(evidence.with_suffix(".log"))
    if case == "truncated":
        ledger.write_bytes(ledger.read_bytes()[:-1])
    if case == "boundary":
        monkeypatch.setattr(receipt_check, "PIN", "0" * 64)
    if case == "output":
        evidence.write_bytes(b"sensitive")
    if case == "metadata":
        ledger.write_bytes(
            prev
            + b"\n"
            + json.dumps(dict(json.loads(row), extra="sensitive"), sort_keys=True).encode()
            + b"\n"
        )
    assert receipt_check.main(root) != 0
    captured = capsys.readouterr()
    assert "sensitive" not in captured.out + captured.err
    assert str(root) not in captured.out + captured.err
