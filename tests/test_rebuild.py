"""Offline snapshot checks never compare empty or redirected output directories."""

import sys
from pathlib import Path

import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.rebuild import artifacts, branch_floor


def files(folder: Path) -> None:
    for name in (
        "dist/example.whl",
        "dist/example.tar.gz",
        "frontend/dist/index.html",
        "frontend/dist/assets/main.js",
    ):
        p = folder / name
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(name)


def test_file_hashes_are_checkout_independent(tmp_path: Path) -> None:
    a, b = tmp_path / "first", tmp_path / "another"
    files(a)
    files(b)
    assert artifacts(a) == artifacts(b)
    changed = b / "frontend/dist/assets/main.js"
    changed.write_text("altered")
    assert artifacts(a) != artifacts(b)
    changed.unlink()
    with pytest.raises(ValueError, match="incomplete"):
        artifacts(b)
    changed.symlink_to(a / "frontend/dist/assets/main.js")
    with pytest.raises(ValueError, match="unexpected"):
        artifacts(b)


def test_missing_empty_or_duplicate_packages_cannot_pass(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="missing"):
        artifacts(tmp_path)
    files(tmp_path)
    extra = tmp_path / "dist/duplicate.whl"
    extra.touch()
    with pytest.raises(ValueError, match="empty"):
        artifacts(tmp_path)
    extra.write_text("other")
    with pytest.raises(ValueError, match="incomplete"):
        artifacts(tmp_path)


@pytest.mark.parametrize(
    ("covered", "total"), [(9499, 10000), (10, 0), (0, 0), (101, 100), (True, 1), (-1, 10)]
)
def test_package_branch_floor_is_exact(covered: int, total: int) -> None:
    with pytest.raises(ValueError):
        branch_floor(covered, total)
    branch_floor(95, 100)
    branch_floor(20, 20)


def test_uv_metadata_is_compared_separately_from_packages(tmp_path: Path) -> None:
    files(tmp_path)
    marker = tmp_path / "dist/.gitignore"
    marker.write_bytes(b"*")
    snapshot = artifacts(tmp_path)
    assert "dist/.gitignore" in snapshot and len(snapshot) == 5
    marker.write_text("unexpected")
    with pytest.raises(ValueError):
        artifacts(tmp_path)
