"""Offline checks for film lineage. Media checks run on the local production files."""

import hashlib
import importlib
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest


@pytest.fixture
def film(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.setattr(sys, "path", ["scripts", *sys.path])
    return importlib.import_module("preview_film")


def test_preview_is_paired_with_its_own_sources_and_the_approved_command(film: ModuleType) -> None:
    report = json.loads(film.REPORT.read_bytes())
    build = json.loads(film.BUILD.read_bytes())
    rc1 = json.loads(Path("docs/release/film.json").read_bytes())
    assert report["product_commit"] == build["product_commit"] == film.REVISION
    assert report["preview_sha256"] == report["recording"]["archive"] == build["preview_sha256"]
    assert report["master_sha256"] == rc1["media"]["ANDAAZ.mp4"]
    assert report["master_sha256"] != report["media"]["ANDAAZ-product.mp4"]
    assert report["checkpoints_seconds"] == rc1["checkpoints_seconds"]
    assert {str(p): film.checksum(p) for p in film.SOURCES} == report["sources"]
    cut = json.loads(film.PLAN.read_bytes())
    assert cut["master"] == report["master_sha256"]
    text = film.captions(cut["captions"], cut["end"])
    assert hashlib.sha256(text.encode()).hexdigest() == report["media"][film.SRT]
    assert "RC1 recording" in {c[1] for c in cut["captions"]}


def test_captions_and_screen_validation_fail_closed(film: ModuleType) -> None:
    for cues in [
        [],
        [(1, "Late", "words")],
        [(0, "Empty", "")],
        [(0, "One", "hi"), (0, "Two", "hi")],
        [(0, "Long", "a" * 19), (1, "Next", "ok")],
    ]:
        with pytest.raises(ValueError):
            film.captions(cues, 173.2)
    black = bytes(320 * 225)
    scene = bytes([40, 160]) * (320 * 225 // 2)
    assert film.match_screen(scene, scene) == 0
    for a, b in ((scene, scene[:-1]), (black, black), (scene, black), (scene, scene[::-1])):
        with pytest.raises(ValueError):
            film.match_screen(a, b)


def test_existing_film_and_link_are_never_overwritten(film: ModuleType, tmp_path: Path) -> None:
    original = tmp_path / "original"
    film.preserve(original, b"first")
    film.preserve(original, b"first")
    alias = tmp_path / "alias"
    alias.symlink_to(original)
    for name in (original, alias):
        with pytest.raises(ValueError):
            film.preserve(name, b"replacement")
    assert original.read_bytes() == b"first"
