"""Guard the private player against wrong revisions, assets and release mixing."""

import importlib
import io
import sys
import zipfile
from pathlib import Path
from types import ModuleType

import pytest


@pytest.fixture
def preview(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.setattr(sys, "path", ["scripts", *sys.path])
    return importlib.import_module("preview")


def test_reject_wrong_revision_and_edited_bundle(preview: ModuleType) -> None:
    original = {"product_commit": preview.REVISION, "assets": {"index.html": "old"}}
    preview.compare(original, original)
    for update in ({"product_commit": "0" * 40}, {"assets": {"index.html": "new"}}, {"extra": 1}):
        with pytest.raises(ValueError, match="drift"):
            preview.compare(original, original | update)
    with pytest.raises(ValueError, match="drift"):
        preview.compare({}, {})


def test_export_only_approved_viewer_and_credits(
    preview: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md", "play.mjs", "private.json"):
        Path(name).write_text(name)
    root = Path("frontend/dist")
    root.mkdir(parents=True)
    (root / "index.html").write_bytes(b"test")
    (root / "private.json").write_bytes(b"do not export")
    assets = {"index.html": preview.sha(b"test")}
    first = preview.package(assets)
    assert preview.package(assets) == first
    with zipfile.ZipFile(io.BytesIO(first)) as archive:
        assert sorted(archive.namelist()) == [
            "LICENSE",
            "START-HERE.txt",
            "THIRD_PARTY_NOTICES.md",
            "frontend/dist/index.html",
            "play.mjs",
        ]
        assert preview.REVISION in archive.read("START-HERE.txt").decode()
    (root / "index.html").write_bytes(b"changed after build")
    with pytest.raises(ValueError, match="digest"):
        preview.package(assets)
    Path("play.mjs").unlink()
    Path("play.mjs").symlink_to("private.json")
    with pytest.raises(ValueError, match="link"):
        preview.package(assets)
