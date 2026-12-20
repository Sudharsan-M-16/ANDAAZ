"""Generate a private local clip and exercise the command offline through retirement."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest

from andaaz.allowance import Allowance
from andaaz.contracts import Utterance
from andaaz.editions import Document, Edit, Passage
from andaaz.inputs import digest
from andaaz.inspection import Documents
from andaaz.local import Permit
from andaaz.privacy import owner_command
from andaaz.selection import Reply, Request
from andaaz.selection_store import HOME

ROOT = Path(__file__).resolve().parents[1]
with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(ROOT), *sys.path])
    from scripts import editions, ingest, inspect_frames, local_choice, retire


def test_local_workflow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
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
            "testsrc2=size=320x180:duration=30:rate=24",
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
        credit="Test",
        dish="Synthetic",
        sha256=digest(path),
    )
    permission = ingest.INBOX / "permission.json"
    permission.write_bytes(permit.model_dump_json().encode())
    project = editions.project(permit, manual=True, prepare_path=path)
    meta = editions.recorded(permit)
    assert meta.preparation_ms is not None
    source_record = editions.MANUAL / permit.sha256 / "media.json"
    original_record = source_record.read_bytes()
    corrupt = json.loads(original_record)
    corrupt["preparation_ms"] += 1
    source_record.write_text(json.dumps(corrupt))
    with pytest.raises(ValueError):
        editions.recorded(permit)
    source_record.write_bytes(original_record)
    project.edits.apply(
        Edit(
            binding=project.binding.key,
            expected_revision=0,
            request_id=str(uuid4()),
            reason="test only",
            action=Document(
                operation="TRANSCRIPT",
                language="en",
                paragraphs=(
                    Passage(line=Utterance(start_ms=3500, end_ms=5000, text="Wait for bubbles.")),
                    Passage(
                        line=Utterance(start_ms=10000, end_ms=12000, text="Add two spoons ghee.")
                    ),
                ),
            ),
        )
        .model_dump_json()
        .encode()
    )
    requests: list[Request] = []

    async def fake(req: Request) -> Reply:
        assert all(im.startswith(b"\xff\xd8") and im.endswith(b"\xff\xd9") for im in req.images)
        assert 1 <= len(req.images) <= 6 and len(req.images) == len(req.labels)
        assert Allowance().entries()[-1].pending
        requests.append(req)
        data = json.dumps(
            dict(
                cue_id="c01",
                selected_frame_id=None,
                observable_state=None,
                gesture_shown="NONE",
                visibility="UNCLEAR",
                reason="The view is unclear.",
            )
        )
        return Reply(
            raw=b"{}" if len(requests) == 1 else data.encode(), tokens_in=22, tokens_out=10
        )

    monkeypatch.setattr(local_choice, "dispatch", fake)

    def cli(*args: str) -> int:
        monkeypatch.setattr(sys, "argv", ["inspect_frames", "manual", *args])
        return owner_command(inspect_frames.main, exclusive=True)

    assert cli() == 0 and not requests and not Allowance().entries()
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    assert cli("--start") == 3 and not requests
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", Mock(return_value=""))
    assert cli("--start") == 3 and not requests
    monkeypatch.setattr("builtins.input", Mock(return_value="START"))
    assert cli("--start") == 0 and len(requests) == 2
    home = HOME / permit.sha256
    (receipt,) = home.glob("*.documents.json")
    before = receipt.read_bytes()
    docs = Documents.model_validate_json(before)
    assert docs.result.stats.abstentions == 1 and docs.result.trace.calls[1].status == "REPAIR"
    stages = docs.result.trace.stage_times_ms
    assert tuple(stages) == ("intake", "frames", "prepare", "selection", "assembly")
    assert cli() == cli("--start") == 0 and len(requests) == 2
    assert cli("--rerun") == 3 and len(requests) == 2
    monkeypatch.setattr("builtins.input", Mock(return_value="RERUN 1"))
    assert cli("--rerun") == 0 and len(requests) == 3 and len(Allowance().entries()) == 2
    assert len(list(home.glob("*.documents.json"))) == 2 and receipt.read_bytes() == before
    assert cli() == 0 and len(requests) == 3
    original = path.read_bytes()
    path.write_bytes(original + b"x")
    assert cli() == 2 and len(requests) == 3
    path.write_bytes(original)
    plan = retire.preview()
    assert home in plan.directories and receipt in {f.path for f in plan.files}
    assert owner_command(lambda: retire.apply(plan.confirmation), exclusive=True) == len(plan.files)
    assert not home.exists() and path.read_bytes() == original and len(Allowance().entries()) == 2
    assert cli() == 2
    out, err = capsys.readouterr()
    assert out.count("44 input tokens · 20 output tokens") == 3
    assert out.count(f"Original media {meta.preparation_ms} ms · human transcript") >= 3
    # Two reads of revision one and the final read after the explicit rerun.
    assert out.count("New calls on reopen · 0") == 3
    assert out.count("This session · source check") >= 3
    assert (
        out.count("Original stages in ms · " + " · ".join(f"{k} {v}" for k, v in stages.items()))
        >= 3
    )
    assert all(
        s not in out + err for s in (permit.sha256, "ghee", "bubbles", str(tmp_path), "Traceback")
    )
    print(
        "Disposable clip · preview, refusal, repair, replay, rerun, source change and withdrawal verified"
    )
    print("Two isolated runs · three simulated replies · no actual model request")
