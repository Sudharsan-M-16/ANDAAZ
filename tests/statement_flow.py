"""Disposable synthetic transcripts for CLI and withdrawal behavior only."""

import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path
from uuid import uuid4

import pytest

from andaaz.contracts import Utterance
from andaaz.editions import Document, Edit, Passage
from andaaz.inputs import digest
from andaaz.local import Permit
from andaaz.privacy import JOBS, owner_command
from andaaz.v1 import Candidates, Transcript

ROOT = Path(__file__).resolve().parents[1]
with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(ROOT), *sys.path])
    from scripts import cards, editions, frames, ingest, retire, statements


def test_statement_command_is_private_immutable_and_withdrawable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    for code in ("frontend", "scripts"):
        Path(code).symlink_to(ROOT / code, target_is_directory=True)
    ingest.INBOX.mkdir(mode=0o700, parents=True)
    Path("data/sources").symlink_to(ROOT / "data/sources", target_is_directory=True)
    path = ingest.INBOX / "recording"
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
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=30",
            "-threads",
            "1",
            "-f",
            "mp4",
            str(path),
        ],
        check=True,
        timeout=20,
    )
    permit = Permit(
        authority="owner",
        permission_ref="synthetic pipeline only",
        local_processing=True,
        public_use=False,
        credit="Isolated test",
        dish="Test only",
        sha256=digest(path),
    )
    (ingest.INBOX / "permission.json").write_bytes(permit.model_dump_json().encode())
    project = editions.project(permit, manual=True, prepare_path=path)

    def change(revision: int, text: str, notes: bool = False, more: str | None = None) -> None:
        action = Document(
            operation="NOTES" if notes else "TRANSCRIPT",
            language="ta-en",
            paragraphs=(Passage(line=Utterance(start_ms=1000, end_ms=3500, text=text)),)
            + ((Passage(line=Utterance(start_ms=5000, end_ms=8000, text=more)),) if more else ()),
        )
        project.edits.apply(
            Edit(
                binding=project.binding.key,
                expected_revision=revision,
                request_id=str(uuid4()),
                reason="synthetic test only",
                action=action,
            )
            .model_dump_json()
            .encode()
        )

    def cli(code: int = 0, command: str = "statements", *args: str) -> str:
        result = subprocess.run(
            [sys.executable, "-m", f"scripts.{command}", "manual", *args],
            env={**os.environ, "PYTHONPATH": str(ROOT) + os.pathsep + str(ROOT / "src")},
            text=True,
            capture_output=True,
            timeout=20,
        )
        assert result.returncode == code, result.stderr
        out = result.stdout + result.stderr
        assert not any(
            t in out
            for t in (
                "spoons",
                "ghee",
                "நெய்",
                "golden brown",
                str(tmp_path),
                permit.sha256,
                "Traceback",
            )
        )
        return out

    change(0, "two spoons ghee", True)
    cli(2)
    change(1, "two spoons ghee")
    assert "saved" in cli()
    home = statements.HOME / permit.sha256
    (transcript,) = home.glob("*.transcript.json")
    (candidates,) = home.glob("*.candidates.json")
    assert home.stat().st_mode & 0o077 == 0
    assert all(p.stat().st_mode & 0o077 == 0 for p in (transcript, candidates))
    doc = Transcript.model_validate_json(transcript.read_bytes())
    cues = Candidates.model_validate_json(candidates.read_bytes())
    (cue,) = cues.cues
    (amount,) = cue.explicit_amounts
    assert doc.source == "HUMAN" and amount.source_span_id == "s0001:0-15"
    assert doc.span(amount.source_span_id) == cue.original_quote == "two spoons ghee"
    assert (amount.value, amount.unit, amount.ingredient) == ("2", "spoon", "ghee")

    def browser(evidence: Path) -> None:
        html = editions.render(path, project)
        subprocess.run(
            ["node", str(ROOT / "tests/statement-browser.mjs"), str(html), str(evidence)],
            check=True,
            timeout=40,
        )

    browser(candidates)
    original = candidates.read_bytes()
    assert "verified" in cli()
    assert original == candidates.read_bytes()
    wrong = json.loads(original)
    wrong["cues"][0]["explicit_amounts"][0]["unit"] = "tablespoon"
    candidates.write_bytes(
        Candidates.model_validate_json(json.dumps(wrong)).model_dump_json().encode()
    )
    cli(2)
    candidates.write_bytes(original)
    change(2, "Add ௨ teaspoons நெய்.")
    assert "saved" in cli()
    assert len(list(home.glob("*.candidates.json"))) == 2 and candidates.read_bytes() == original
    browser(next(p for p in home.glob("*.candidates.json") if p != candidates))
    change(3, "Wait for golden brown.")
    assert "LOW" in cli(command="frames")
    folder = frames.HOME / permit.sha256
    (pack,) = folder.glob("*.zip")
    with zipfile.ZipFile(pack) as bundle:
        (metadata,) = [n for n in bundle.namelist() if n.endswith("/inspection.json")]
        (candidate,) = [n for n in bundle.namelist() if n.endswith("/candidates.json")]
        index = json.loads(bundle.read(metadata))
        assert index["cues"] == {"c01": {"status": "LOW", "eligible": []}}
        (image,) = Candidates.model_validate_json(bundle.read(candidate)).cues[0].candidate_frames
        assert image.visibility_hint == "DARK"
    assert "verified" in cli(command="frames")
    print("Synthetic dark clip · no eligible frame · identical ZIP verified")
    change(4, "Wait for golden brown.", more="Add two spoons ghee.")
    assert "saved" in cli(0, "frames", "--cards")
    assert "Private review" in cli(0, "frames", "--read-cards")
    existing = set((JOBS / "books").glob("library-*.html"))
    assert "Private review" in cli(0, "frames", "--read-cards")
    assert existing == set((JOBS / "books").glob("library-*.html"))
    card_home = cards.HOME / permit.sha256
    (view,) = card_home.glob("*.cards.json")
    damaged = json.loads(view.read_bytes())
    assert len(damaged["cue_cards"]) == 2
    damaged["cue_cards"][0]["evidence_refs"][0]["id"] = "s0001:9-99"
    view.write_text(json.dumps(damaged))
    assert "quarantined 1" in cli(6, "frames", "--cards")
    assert "Private review" in cli(6, "frames", "--read-cards")
    (partial,) = set((JOBS / "books").glob("library-*.html")) - existing
    assert b'id="proof-1"' not in partial.read_bytes()
    assert b'id="proof-2"' in partial.read_bytes()
    (report,) = card_home.glob("*.quarantine-*.json")
    result = json.loads(report.read_bytes())
    assert result["rejections"][0]["error_codes"] == ["V07"]
    assert len(result["cue_cards"]) == 1 and result["cue_cards"][0]["cue_id"] == "c02"
    assert result["cue_cards"][0]["explicit_amounts"][0]["unit"] == "spoon"
    assert "golden brown" not in report.read_text() and "golden brown" in view.read_text()
    print("Invalid span quarantined with V07 · second statement retained")
    plan = retire.preview()
    assert home in plan.directories and {candidates, transcript} <= {f.path for f in plan.files}
    assert folder in plan.directories and pack in {f.path for f in plan.files}
    assert card_home in plan.directories and {view, report} <= {f.path for f in plan.files}
    assert (existing | {partial}) <= {f.path for f in plan.files}
    assert owner_command(lambda: retire.apply(plan.confirmation), exclusive=True) == len(plan.files)
    assert not home.exists() and path.exists() and (JOBS / "withdrawn" / permit.sha256).exists()
    assert not folder.exists() and not card_home.exists()
    assert not any(p.exists() for p in existing | {partial})
    cli(2, "frames", "--read-cards")
    cli(2, "frames")
    print("Withdrawal verified on disposable files · retained original · blocked re-entry")
    cli(2)
