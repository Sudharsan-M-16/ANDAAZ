"""Explicit FFmpeg and real browser fault checks on temporary, test-only fixtures."""

import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from andaaz.contracts import Utterance
from andaaz.editions import Document, Edit, Passage, Position, Withdraw
from andaaz.inputs import digest
from andaaz.local import Permit, inspect_input

ROOT = Path(__file__).resolve().parents[1]
with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(ROOT), *sys.path])
    from scripts.editions import main, project
    from scripts.library import selected


@pytest.mark.parametrize("audio", ["absent", "silence", "signal"])
def test_time_correction_and_manual_recovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, audio: str
) -> None:
    monkeypatch.chdir(tmp_path)
    for name in ("scripts", "frontend", "data/sources"):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.symlink_to(ROOT / name, target_is_directory=True)
    inbox = Path("data/jobs/intake")
    inbox.mkdir(mode=0o700, parents=True)
    source = inbox / "recording"
    # A labelled test pattern suffices for media clocks. No generated speech or inference.
    sounds = (
        []
        if audio == "absent"
        else [
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=16000:cl=mono:d=30"
            if audio == "silence"
            else "sine=frequency=440:duration=30",
        ]
    )
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-n",
            "-f",
            "lavfi",
            "-i",
            "color=size=96x54:duration=30:rate=24",
            *sounds,
            "-threads",
            "1",
            "-f",
            "mp4",
            str(source),
        ],
        check=True,
        timeout=25,
    )
    permit = Permit(
        authority="owner",
        permission_ref="generated test fixture",
        local_processing=True,
        public_use=False,
        credit="Isolated test fixture",
        dish="Only for tests",
        sha256=digest(source),
    )
    if audio == "absent":
        with pytest.raises(ValueError, match="audio"):
            inspect_input(source)
    (inbox / "permission.json").write_bytes(permit.model_dump_json().encode())
    p = project(permit, manual=True, prepare_path=source)
    assert p.binding.audio == (audio == "signal")
    stale = permit.model_copy(update={"permission_ref": "changed"})
    with pytest.raises(ValueError):
        project(stale, manual=True)
    assert project(permit, manual=True) == p

    def run(mode: str, expected: int = 0) -> None:
        monkeypatch.setattr(sys, "argv", ["edition", mode, "--manual"])
        assert main() == expected

    def change(action: Document | Position | Withdraw, revision: int) -> None:
        edit = Edit(
            binding=p.binding.key,
            expected_revision=revision,
            request_id=str(uuid4()),
            reason="Test only",
            action=action,
        )
        (inbox / "edition.json").write_bytes(edit.model_dump_json().encode())
        run("apply")

    run("status")
    run("read", 2)
    change(
        Document(
            operation="NOTES",
            language="en",
            paragraphs=(
                Passage(line=Utterance(start_ms=2000, end_ms=4000, text="Add two cups of salt.")),
            ),
        ),
        0,
    )
    change(Position(operation="REPLAY", line=1, at_ms=5500), 1)
    result = p.book().chapter
    assert result.origin.kind == "NOTES" and result.replays[0].at_ms == 5500
    (inbox.parent / "collection.json").write_text(
        json.dumps(
            {
                "version": "private-collection-1",
                "include": [{"permit": permit.model_dump(), "reviews": False, "edition": "manual"}],
            }
        )
    )
    assert list(selected("collection")) == [p.book()]
    if audio == "absent":
        run("read")
        [path] = list((inbox.parent / "books").glob("library-*.html"))
        subprocess.run(["node", "scripts/edition-check.mjs", str(path)], timeout=35, check=True)
    change(Withdraw(operation="WITHDRAW", revision=2), 2)
    assert not p.book().chapter.replays
    if audio == "signal":
        # A software test of the contributor contract. The signal has no human voice.
        change(
            Document(
                operation="TRANSCRIPT",
                language="ta-en",
                paragraphs=(
                    Passage(
                        line=Utterance(
                            start_ms=2000,
                            end_ms=6500,
                            text="இரண்டு கப் பால் சேர்க்கவும். Add one spoon of sugar.",
                        )
                    ),
                    Passage(line=Utterance(start_ms=7800, end_ms=9000, text="Add some salt.")),
                ),
            ),
            3,
        )
        run("read")
        [path] = list((inbox.parent / "books").glob("library-*.html"))
        subprocess.run(["node", "scripts/binding-check.mjs", str(path)], timeout=35, check=True)
    assert digest(source) == permit.sha256
    (p.video.parent / "stray").touch()
    with pytest.raises(ValueError, match="mismatched"):
        project(permit, manual=True)
