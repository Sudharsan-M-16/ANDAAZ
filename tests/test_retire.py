"""Every destructive path in this file runs only inside a disposable test directory."""

import hashlib
import os
import sys
from pathlib import Path

import pytest

from andaaz.cache import fingerprint
from andaaz.contracts import Utterance
from andaaz.library import Chapter, Origin, Shelf, assemble
from andaaz.local import Permit, check_partition
from andaaz.privacy import JOBS, WITHDRAWN, owner_command
from andaaz.vault import encode

ROOT = Path(__file__).resolve().parents[1]
with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(ROOT), *sys.path])
    from scripts import ingest, library, retire, vault


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Permit, Permit]:
    monkeypatch.chdir(tmp_path)
    ingest.INBOX.mkdir(parents=True, mode=0o700)
    Path("data/sources").symlink_to(ROOT / "data/sources", target_is_directory=True)
    path = ingest.INBOX / "recording"
    path.write_bytes(b"synthetic test only")
    permit = Permit(
        authority="owner",
        permission_ref="fixture consent",
        local_processing=True,
        public_use=False,
        sha256=sha(path.read_bytes()),
        dish="Test",
        credit="Test only",
    )
    (ingest.INBOX / "permission.json").write_text(permit.model_dump_json())
    other = permit.model_copy(update={"sha256": sha(b"other"), "dish": "Other"})
    return permit, other


def copies(permits: tuple[Permit, ...]) -> tuple[Path, Path]:
    items = tuple(library.Selection(permit=p, reviews=False, edition="manual") for p in permits)
    doc = library.Collection(version="private-collection-1", include=items)
    (JOBS / "collection.json").write_text(doc.model_dump_json())
    films = [p.sha256[:12].encode() for p in permits]
    chapters: list[Chapter] = []
    for p, raw in zip(permits, films, strict=True):
        origin = Origin(
            title=p.dish,
            credit=p.credit,
            source=p.sha256,
            proxy=sha(raw),
            length_ms=30000,
            offset_ms=0,
            language="en",
            kind="HUMAN",
            engine=None,
            revision="a" * 64,
        )
        line = Utterance(start_ms=0, end_ms=3000, text="Heat the pan.")
        chapters.append(assemble(origin, (line,), ((),), tuple(range(0, 30000, 125))))
    shelf = Shelf(chapters=tuple(chapters))
    return (
        library.publish_local(library.OUTPUT, library.render(shelf, iter(films), "ok()", "p{}")),
        library.publish_local(
            vault.BACKUPS,
            encode(shelf, permits, iter(films), fingerprint(doc.model_dump())),
            backup=True,
        ),
    )


def test_explicit_shared_scope_and_blocked_reuse(workspace: tuple[Permit, Permit]) -> None:
    permit, other = workspace
    unchanged = copies((other,))
    mixed = copies(workspace)
    local = copies((permit,))
    plan = retire.preview()
    assert plan.confirmation.startswith("REMOVE SHARED ")
    assert {p.path for p in plan.files} == {*mixed, *local}
    assert sum(p.recordings > 1 for p in plan.files) == 2
    assert not WITHDRAWN.exists()
    with pytest.raises(ValueError):
        retire.apply(plan.confirmation.replace("SHARED ", ""))
    assert all(p.exists() for p in (*mixed, *local)) and not WITHDRAWN.exists()
    assert retire.apply(plan.confirmation) == 4
    assert all(not p.exists() for p in (*mixed, *local))
    assert all(p.exists() for p in unchanged)
    assert (JOBS / "collection.json").is_file()
    check_partition(other.sha256)
    assert (ingest.INBOX / "recording").read_bytes() == b"synthetic test only"
    assert permit.permission_ref not in (WITHDRAWN / permit.sha256).read_text()
    with pytest.raises(ValueError, match="withdrawn"):
        ingest.request()
    with pytest.raises(ValueError, match="withdrawn"):
        retire.apply(plan.confirmation)
    with pytest.raises(ValueError, match="withdrawn"):
        check_partition(permit.sha256)


@pytest.mark.parametrize(
    "change",
    [
        "permit",
        "input",
        "same-bytes",
        "added",
        "lost",
        "directory",
        "corrupt",
        "symlink",
        "link",
        "fifo",
        "unexpected",
    ],
)
def test_stale_plan_never_touches_other_files(
    workspace: tuple[Permit, Permit], change: str
) -> None:
    target, safe = copies(workspace[:1])
    plan = retire.preview()
    assert plan.confirmation.startswith("REMOVE ") and "SHARED" not in plan.confirmation
    if change == "permit":
        (ingest.INBOX / "permission.json").write_text(
            workspace[0].model_copy(update={"credit": "new"}).model_dump_json()
        )
    elif change == "input":
        (ingest.INBOX / "recording").write_bytes(b"changed")
    elif change == "same-bytes":
        new = JOBS / "unrelated"
        new.write_bytes(target.read_bytes())
        new.replace(target)
    elif change == "added":
        copies(workspace)
    elif change == "lost":
        target.rename(JOBS / "moved")
    elif change == "directory":
        target.parent.rename(JOBS / "outside")
        target.parent.symlink_to((JOBS / "outside").resolve(), target_is_directory=True)
    elif change == "corrupt":
        target.write_bytes(b"tampered")
    elif change == "unexpected":
        (target.parent / "personal.html").write_text("private notes")
    else:
        if change == "link":
            (JOBS / "other").hardlink_to(target)
        else:
            target.unlink()
            if change == "fifo":
                os.mkfifo(target)
            else:
                target.symlink_to(safe.resolve())
    with pytest.raises((OSError, ValueError)):
        retire.apply(plan.confirmation)
    assert safe.is_file() and not WITHDRAWN.exists()


def test_interruption_is_explicit_and_access_stays_blocked(
    workspace: tuple[Permit, Permit],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    files = copies(workspace[:1])
    plan = retire.preview()

    def fail(_: retire.File) -> None:
        raise OSError("synthetic disk failure")

    monkeypatch.setattr(retire, "_remove", fail)
    with pytest.raises(retire.Partial):
        retire.apply(plan.confirmation)
    with pytest.raises(ValueError, match="withdrawn"):
        ingest.request()
    assert all(p.is_file() for p in files)


def test_workspace_lock_refuses_concurrent_writers(workspace: tuple[Permit, Permit]) -> None:
    assert ingest.request()[1] == workspace[0]
    assert owner_command(lambda: owner_command(lambda: 0, exclusive=True)) == 2
    assert owner_command(lambda: owner_command(lambda: 0), exclusive=True) == 2
    assert owner_command(lambda: owner_command(lambda: 0)) == 0
    assert owner_command(lambda: 0, exclusive=True) == 0


def test_preview_redacts_and_decline_is_harmless(
    workspace: tuple[Permit, Permit],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    paths = copies(workspace[:1])
    monkeypatch.setattr(sys, "argv", ["retire", "preview"])
    assert retire.main() == 0
    output = capsys.readouterr().out
    assert retire.preview().confirmation in output and workspace[0].permission_ref not in output
    assert "Heat the pan" not in output
    monkeypatch.setattr(sys, "argv", ["retire", "apply"])

    def decline(_: str) -> str:
        return "no"

    monkeypatch.setattr("builtins.input", decline)
    assert retire.main() == 2
    assert all(p.exists() for p in paths) and not WITHDRAWN.exists()


def test_interrupted_job_requires_exact_permission_and_only_known_assets(
    workspace: tuple[Permit, Permit],
) -> None:
    from uuid import uuid4

    jobs = (ingest.JOBS / f"work-{uuid4()}", ingest.JOBS / f"work-{uuid4()}")
    for permit, folder in zip(workspace, jobs, strict=True):
        folder.mkdir(mode=0o700, parents=True)
        (folder / "permission.json").write_text(permit.model_dump_json())
        (folder / "clip.webm").write_bytes(b"temporary fixture")
    plan = retire.preview()
    assert len(plan.directories) == 1
    selected = plan.directories[0]
    assert selected == jobs[0]
    unrelated = selected / "owner-notes.txt"
    unrelated.write_text("Do not touch")
    with pytest.raises(ValueError):
        retire.apply(plan.confirmation)
    assert unrelated.is_file() and not WITHDRAWN.exists()
    unrelated.rename(JOBS / "retained-notes.txt")
    plan = retire.preview()
    assert retire.apply(plan.confirmation) == 2
    assert (jobs[1] / "clip.webm").is_file() and not selected.exists()


def test_linked_revocation_folder_fails_closed(workspace: tuple[Permit, Permit]) -> None:
    WITHDRAWN.symlink_to(ingest.INBOX.resolve(), target_is_directory=True)
    with pytest.raises(OSError):
        check_partition(workspace[0].sha256)
    assert not (ingest.INBOX / workspace[0].sha256).exists()


def test_tm16_failed_object_reports_verified_remainder(
    workspace: tuple[Permit, Permit],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    files = copies(workspace[:1])
    unrelated = copies(workspace[1:])
    plan = retire.preview()
    unlink = os.unlink
    calls: list[str] = []

    def fail_second(name: str, *, dir_fd: int) -> None:
        calls.append(name)
        if len(calls) == 2:
            raise OSError("private diagnostic")
        unlink(name, dir_fd=dir_fd)

    def confirm(_: str) -> str:
        return plan.confirmation

    monkeypatch.setattr(os, "unlink", fail_second)
    monkeypatch.setattr(sys, "argv", ["retire", "apply"])
    monkeypatch.setattr("builtins.input", confirm)
    assert retire.main() == 3
    log = capsys.readouterr().err
    assert "DELETE_PARTIAL" in log and "1 remaining" in log and "0 unchecked" in log
    assert "private diagnostic" not in log and workspace[0].sha256 not in log
    assert len(calls) == 2 and sum(p.exists() for p in files) == 1
    assert all(p.is_file() for p in unrelated)
    assert (WITHDRAWN / workspace[0].sha256).is_file()
    with pytest.raises(ValueError, match="withdrawn"):
        ingest.request()


def test_uncheckable_remains_distinct_from_absent(workspace: tuple[Permit, Permit]) -> None:
    paths = copies(workspace[:1])
    plan = retire.preview()
    paths[0].unlink()
    paths[1].parent.chmod(0o777)
    assert retire.check_remaining(plan) == (0, 1)
