"""No reference labels, video or model are needed to test the intake boundary."""

import importlib
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

from andaaz.inputs import digest
from andaaz.scoring import Identity


@pytest.fixture
def reserve(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    return importlib.import_module("scripts.product.reserve")


def test_page_preserves_reserve_identity_and_screen_separation(reserve: ModuleType) -> None:
    html = reserve.page()
    assert reserve.identity().model_dump_json() in html
    assert html.count('max="84"') == 4
    assert "pumpkin" not in html.lower() and "90 seconds" not in html
    assert "nomiku-screening.json" in html and "nomiku-labels.json" in html
    assert "CC BY 4.0" in html and "Pkwong89" in html
    assert "clip.webm" in html and "<track" not in html


def test_screen_cannot_enter_scoring(reserve: ModuleType) -> None:
    for raw in (
        b"",
        b"[]",
        b"null",
        b"x" * (reserve.LIMIT + 1),
        b'{"independent":false,"independent":true}',
        b'{"origin":"human","independent":true,"rows":[]}',
        b'{"status":"screening_only","independent":false,"rows":[],"eligible_for_scoring":false}',
    ):
        with pytest.raises(ValueError):
            reserve.rows_received(raw)


def test_synthetic_structure_never_grants_trial_permission(
    reserve: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(reserve, "ROOT", tmp_path)
    clip = tmp_path / "clip.webm"
    clip.write_bytes(b"synthetic test bytes")
    spec = Identity(source="f" * 64, video=digest(clip), start=0, end=1000)
    monkeypatch.setattr(reserve, "identity", lambda: spec)
    assert reserve.status() == 2
    row: dict[str, object] = {
        "quote": "synthetic test",
        "start": 0,
        "end": 1000,
        "visible": "none",
        "targets": [],
        "seen": "",
        "measures": [],
        "unknown": False,
    }
    entry: dict[str, object] = {
        "manifest": spec.model_dump(),
        "rows": [row],
        "origin": "human",
        "independent": True,
    }
    file = tmp_path / "nomiku-labels.json"
    for patch in [
        {"independent": False},
        {"independent": 1},
        {"rows": [dict(row, end=1001)]},
        {"rows": [dict(row, visible="clear")]},
        {"manifest": dict(spec.model_dump(), video="0" * 64)},
    ]:
        file.write_text(json.dumps(entry | patch))
        assert reserve.status() == 2
    file.write_text(json.dumps(entry))
    assert reserve.status() == 0
    assert "Authorship, owner consent and release remain unverified" in capsys.readouterr().out
    note = tmp_path / "nomiku-screening.json"
    note.write_bytes(b"{}")
    assert reserve.status() == 2
    note.unlink()
    clip.write_bytes(b"different synthetic test bytes")
    assert reserve.status() == 2
    file.unlink()
    file.symlink_to(clip)
    assert reserve.status() == 2
    assert "synthetic test" not in capsys.readouterr().out
