"""The owner page must remain local and must not change what the study counted."""

import hashlib
import json
import sys
from html import escape
from pathlib import Path

import pytest


def test_full_size_capture_requires_matching_digest(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product import desk

    record = json.loads(Path("docs/release/film.json").read_bytes())
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(desk, "ROOT", tmp_path)
    assert "unavailable" in desk.capture_link(record, "first")
    image = Path("artifacts/film/probe/first.png")
    image.parent.mkdir(parents=True)
    image.write_bytes(b"unrelated screen")
    with pytest.raises(ValueError, match="changed Strands capture"):
        desk.capture_link(record, "first")
    (image.parent / "exit.png").symlink_to(image.resolve())
    with pytest.raises(ValueError, match="direct workspace"):
        desk.capture_link(record, "exit")


def test_run_details_reject_drift_from_the_recorded_turn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product import desk

    record = json.loads(Path("docs/release/film.json").read_bytes())
    raw = Path("docs/release/film-proof.json").read_bytes()
    report = desk.run_details(record, raw)
    assert "10,184 ms" in report and "2,459 ms" in report
    assert 'data-response="107.8"' in report and 'data-response="115.3"' in report
    assert report.count("30.750 s") == 2
    with pytest.raises(ValueError):
        desk.run_details(record, raw.replace(b"10184", b"10185"))
    with pytest.raises(ValueError):
        desk.run_details({**record, "command_sha256": "1" * 64}, raw)
    with pytest.raises(ValueError):
        desk.run_details({**record, "checkpoints_seconds": {"first": 1, "exit": 2}}, raw)


def test_handoff_uses_frozen_text_and_public_receipt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    workspace = Path.cwd()
    monkeypatch.setattr(sys, "path", [str(workspace), *sys.path])
    from scripts.product import desk

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(desk, "ROOT", tmp_path)
    receipt = Path(f"evidence/{desk.SIGNED_OUT}.txt")
    receipt.parent.mkdir()
    receipt.write_bytes((workspace / receipt).read_bytes())
    docs = Path("docs/submission")
    for parent in (desk.KIT, docs):
        parent.mkdir(parents=True)
        for name in ("youtube.txt", "writeup.md"):
            (parent / name).write_bytes((workspace / docs / name).read_bytes())
    title, description = (docs / "youtube.txt").read_text().strip().split("\n\n", 1)
    assert desk.handoff() == {
        "PUBLIC": desk.SIGNED_OUT,
        "REPOSITORY": "https://github.com/Sudharsan-M-16/ANDAAZ",
        "TITLE": escape(title),
        "DESCRIPTION": escape(description),
        "WRITEUP": escape((docs / "writeup.md").read_text().strip()),
    }
    for parent, name in ((desk.KIT, "youtube.txt"), (docs, "writeup.md")):
        path = parent / name
        original = path.read_bytes()
        path.write_bytes(original.splitlines()[0])
        with pytest.raises(ValueError, match="approved kit"):
            desk.handoff()
        path.write_bytes(original)
    # A concurrent replacement cannot enter the page after the approved bytes were read.
    upload = desk.KIT / "youtube.txt"
    read_bytes = Path.read_bytes
    snapshot = upload.read_bytes()

    def swap_after_read(path: Path) -> bytes:
        data = read_bytes(path)
        if path == upload:
            path.write_text("Changed title\n\nMissing credits")
        return data

    with monkeypatch.context() as swap:
        swap.setattr(Path, "read_bytes", swap_after_read)
        assert desk.handoff()["DESCRIPTION"] == escape(description)
    with pytest.raises(ValueError, match="approved kit"):
        desk.handoff()
    upload.write_bytes(snapshot)
    receipt.write_text("public")
    with pytest.raises(ValueError, match="changed public observation"):
        desk.handoff()
    different = b"Anonymous 200 https://github.com/example/other\n"
    identifier = hashlib.sha256(different).hexdigest()
    (receipt.parent / f"{identifier}.txt").write_bytes(different)
    monkeypatch.setattr(desk, "SIGNED_OUT", identifier)
    with pytest.raises(ValueError, match="repository address"):
        desk.handoff()


def test_matrix_contains_only_local_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.desk import PUBLIC, decisions, link

    source = (PUBLIC / "quality.md").read_text()
    result = decisions(source)
    assert result.count("<details ") == 33
    assert result.count('href="../../docs/') == 33
    for path in (
        "//example.org/sample.md",
        "file:///private.md",
        "../../../elsewhere.json",
        "%20.md",
    ):
        with pytest.raises(ValueError):
            link(path)
    quoted = decisions(source.replace("Water at 30.750 s", "<untrusted> & words"))
    assert "&lt;untrusted&gt; &amp; words" in quoted and "<untrusted>" not in quoted
    with pytest.raises(ValueError, match="incomplete"):
        decisions(source.partition("## Engineering")[0])
    with pytest.raises(ValueError, match="invalid quality"):
        decisions(source + source)


def test_owner_table_preserves_misses_and_hidden_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.desk import REPORT, read, table

    data = read(REPORT)
    noodles = data["recordings"]["noodles"]
    result = table("noodles", noodles)
    assert "16 actions · 10 visible · 6 without a visual target" in result
    assert "<td>0/10</td>" in result and "<td>N/A</td>" in result
    assert "abstained on 0 of 6" in result
    with pytest.raises(ValueError, match="inconsistent selection count"):
        table("noodles", {**noodles, "jointly_possible": 0})
