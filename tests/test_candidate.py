"""Release selection is closed over the recorded, credited sources."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("candidate", Path("scripts/candidate.py"))
assert spec and spec.loader
candidate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)


def test_manifest_contains_both_sources_and_no_owner_assets() -> None:
    approved: dict[str, str] = candidate.approved_media()
    assert len(approved) == 47
    assert sorted(p for p in approved if p.endswith("CREDITS.txt")) == [
        "held-out/CREDITS.txt",
        "lesson/CREDITS.txt",
    ]
    assert all(p.startswith(("lesson/", "held-out/")) and len(d) == 64 for p, d in approved.items())


def test_linked_files_and_missing_inputs_stop_release(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="missing or altered"):
        candidate.verify(tmp_path)
    (tmp_path / "link").symlink_to(Path("README.md").resolve())
    with pytest.raises(ValueError, match="linked"):
        candidate.verify(tmp_path)
    with pytest.raises(ValueError, match="unsafe"):
        candidate.verify(tmp_path / "elsewhere")


def test_tampering_and_extra_files_block_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    approved: dict[str, str] = candidate.approved_media()
    index = tmp_path / "index.html"
    index.write_text(
        '<link href="/assets/index-safe.css"><script src="/assets/index-safe.js"></script>'
    )
    entries = {
        **approved,
        "index.html": "d",
        "assets/index-safe.css": "x",
        "assets/index-safe.js": "y",
    }

    def inventory(_root: Path) -> dict[str, str]:
        return entries

    monkeypatch.setattr(candidate, "files", inventory)
    assert candidate.verify(tmp_path) == entries
    index.write_text(index.read_text() + '<script src="https://example.invalid/x"></script>')
    with pytest.raises(ValueError, match="external"):
        candidate.verify(tmp_path)
    entries["owner/private.json"] = "x"
    with pytest.raises(ValueError, match="asset count"):
        candidate.verify(tmp_path)
    entries["lesson/CREDITS.txt"] = "x"
    with pytest.raises(ValueError, match="missing or altered"):
        candidate.verify(tmp_path)
