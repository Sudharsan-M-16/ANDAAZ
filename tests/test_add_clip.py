"""Safety guards before decoding, caching or replacing any local file."""

import json
import os
import sys
from pathlib import Path
from typing import Never

import pytest
from pydantic import ValidationError

from andaaz.dictation import Choice
from andaaz.inputs import digest
from andaaz.local import Permit
from andaaz.privacy import JOBS

ROOT = Path(__file__).resolve().parents[1]
with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(ROOT), *sys.path])
    from scripts import add_clip, ingest


@pytest.fixture
def clip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> add_clip.Import:
    monkeypatch.chdir(tmp_path)
    Path("data").mkdir()
    Path("data/sources").symlink_to(ROOT / "data/sources", target_is_directory=True)
    parent = tmp_path / "private"
    parent.mkdir(mode=0o700)
    path = parent / "clip with spaces.mp4"
    permission = parent / "permission.json"
    path.write_bytes(b"synthetic media test")
    permit = Permit(
        authority="owner",
        local_processing=True,
        public_use=False,
        dish="மிளகு",
        credit="Fixture",
        permission_ref="for test only",
        sha256=digest(path),
    )
    permission.write_text(permit.model_dump_json())

    def no_asr(*_: object) -> Never:
        pytest.fail("unexpected speech recognition")

    monkeypatch.setattr(add_clip.dictate, "execute", no_asr)
    return add_clip.Import(path, permission, Choice(variant="small", hint="ta"))


@pytest.mark.parametrize("hint", ["en", "ta", "hi", "auto"])
def test_check_only_never_stages_or_invokes_asr(
    clip: add_clip.Import, monkeypatch: pytest.MonkeyPatch, hint: str
) -> None:
    def inspect(p: Path) -> int:
        assert p == clip.recording
        return 32000

    monkeypatch.setattr(add_clip, "inspect_input", inspect)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "add_clip",
            "--recording",
            str(clip.recording),
            "--permission",
            str(clip.permission),
            "--language",
            hint,
            "--check-only",
        ],
    )
    assert add_clip.main() == 0
    assert not JOBS.exists()


@pytest.mark.parametrize(
    "problem",
    [
        "changed",
        "denied",
        "grant",
        "duplicate",
        "sibling",
        "pipe",
        "link",
        "parent",
        "revoked",
        "missing",
    ],
)
def test_bad_admission(
    clip: add_clip.Import, problem: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(_path: Path) -> Never:
        pytest.fail("media processing before consent")

    monkeypatch.setattr(add_clip, "inspect_input", refused)
    p = clip.permission
    if problem == "changed":
        clip.recording.write_bytes(b"different")
    elif problem == "denied":
        p.write_text(json.dumps({**json.loads(p.read_text()), "local_processing": False}))
    elif problem == "grant":
        p.write_text(json.dumps({**json.loads(p.read_text()), "public_use": True}))
    elif problem == "duplicate":
        p.write_text('{"local_processing":true,' + p.read_text()[1:])
    elif problem == "sibling":
        os.link(clip.recording, "second")
    elif problem == "pipe":
        clip.recording.unlink()
        os.mkfifo(clip.recording)
    elif problem == "link":
        p.rename("other")
        p.symlink_to(Path("other").resolve())
    elif problem == "parent":
        root = clip.recording.parent
        root.rename(root.with_name("origin"))
        root.symlink_to("origin", target_is_directory=True)
    elif problem == "revoked":
        key = clip.permit().sha256
        (JOBS / "withdrawn").mkdir(parents=True)
        (JOBS / "withdrawn" / key).touch()
    else:
        p.unlink()
    with pytest.raises((OSError, ValueError)):
        clip.execute(check_only=False, cached_only=False)
    assert not ingest.INBOX.exists()


def test_active_workspace_never_replaced(
    clip: add_clip.Import, monkeypatch: pytest.MonkeyPatch
) -> None:
    permit = clip.permit()
    JOBS.mkdir()
    path = clip.stage(permit, clip.read(permit))
    assert ingest.request() == (path, permit)
    note = ingest.INBOX / "edition.json"
    note.write_text("private work")
    ino = path.stat().st_ino
    assert clip.stage(permit, clip.read(permit)) == path
    changed = permit.model_copy(update={"dish": "different title"})
    clip.permission.write_text(changed.model_dump_json())
    with pytest.raises(ValueError, match="different active"):
        clip.execute(check_only=False, cached_only=False)
    assert path.stat().st_ino == ino
    assert note.read_text() == "private work"
    assert ingest.request() == (path, permit)


def test_invalid_hint() -> None:
    with pytest.raises(ValidationError):
        Choice.model_validate({"variant": "small", "hint": "unknown"})
