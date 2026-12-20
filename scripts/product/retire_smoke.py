"""Test source withdrawal only inside a fresh copy of the approved development job."""

import os
import subprocess
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from scripts import dictate, editions, ingest, library, retire, vault
from scripts.product.intake import WORK
from scripts.rc2.media import clip

from andaaz.dictation import Choice
from andaaz.editions import Edit, Position
from andaaz.inputs import digest
from andaaz.local import LocalLesson
from andaaz.privacy import WITHDRAWN, owner_command
from andaaz.retirement import names
from andaaz.review import Edit as AmountEdit
from andaaz.review import Journal
from andaaz.session import checked_bytes


def copied(root: Path, path: Path) -> None:
    target = root / path
    target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with target.open("xb") as out:
        out.write(checked_bytes(WORK / path, 100_000_000))


def main() -> None:
    source = clip("pasta")
    if any(p.is_symlink() for p in (WORK, *WORK.parents)) or any(
        (WORK / name).resolve() != Path(name).resolve()
        for name in ("scripts", "frontend", "data/sources")
    ):
        raise ValueError("unsafe sandbox")
    choice = Choice(variant="small", hint="auto")
    with chdir(WORK):
        path, permit = ingest.request()
        if (permit.authority, permit.sha256, permit.permission_ref) != (
            "licensed",
            source.sha256,
            source.review,
        ):
            raise ValueError("different recording")
        job = ingest.verified_job(permit)
        meta = editions.recorded(permit)
        drafts = dictate.plan(meta, choice)
        folders = (job, editions.MANUAL / permit.sha256, drafts.home)
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve(strict=True)
        for name in ("scripts", "frontend", "data/sources", "docs"):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(Path(name).resolve(), target_is_directory=True)
        for item in (path, ingest.INBOX / "permission.json"):
            copied(root, item)
        for folder in folders:
            for child in names(WORK / folder):
                copied(root, folder / child)
        with chdir(root):
            if Path.cwd() != root or library.HOME.resolve() != root / "data/jobs":
                raise ValueError("must run in isolated copy")
            doc = library.Collection(
                version="private-collection-1",
                include=(library.Selection(permit=permit, reviews=False),),
            )
            (library.HOME / "collection.json").write_text(doc.model_dump_json())
            reader = library.create("current")
            backup = vault.save()
            subprocess.run(
                ["node", "scripts/private.mjs", str(job)],
                check=True,
                timeout=90,
                stdout=subprocess.PIPE,
            )
            journal = Journal(
                LocalLesson.model_validate_json((job / "result.json").read_bytes()),
                library.HOME / "reviews",
            )
            journal.apply(
                AmountEdit(
                    cue=1,
                    expected_revision=0,
                    request_id=str(uuid4()),
                    reviewer="Test fixture",
                    reason="Disposable scope test only",
                    amount=None,
                )
            )
            book = editions.project(permit, draft=choice)
            fixture = Edit(
                binding=book.binding.key,
                expected_revision=0,
                request_id=str(uuid4()),
                reason="Disposable replay test only",
                action=Position(operation="REPLAY", line=1, at_ms=500),
            )
            book.edits.apply(fixture.model_dump_json().encode())
            plan = retire.preview()
            paths = {p.path for p in plan.files}
            if not {
                reader,
                backup,
                journal.path,
                book.edits.folder / "001.json",
                drafts.home / "response-1.json",
                job / "clip.webm",
            } <= paths or not any(p.name.startswith("lesson-") for p in paths):
                raise ValueError("incomplete scope")
            if not all(p.resolve(strict=True).is_relative_to(root / "data/jobs") for p in paths):
                raise ValueError("outside disposable sandbox")
            expected = len(paths)
            if owner_command(lambda: retire.apply(plan.confirmation), exclusive=True) != expected:
                raise ValueError("unexpected withdrawal count")
            if (
                not (WITHDRAWN / permit.sha256).is_file()
                or digest(path) != permit.sha256
                or any(p.exists() for p in paths)
            ):
                raise ValueError("incorrect removal")
            try:
                ingest.request()
            except ValueError as err:
                if str(err) != "source withdrawn":
                    raise
            else:
                raise ValueError("withdrawn source available")
            print(
                "Disposable copy only. Removed and verified absent",
                expected,
                "files in",
                len(plan.directories),
                "working directories and managed playback locations.",
            )
            print(
                "Includes ASR, model receipts, draft, test review and replay, private viewer, offline library and backup. Reuse refused."
            )
    if digest(WORK / path) != source.sha256 or not (WORK / job / "result.json").is_file():
        raise ValueError("development recording changed")
    print("Original development job retained. Source SHA-256", source.sha256)


if __name__ == "__main__":
    os.umask(0o077)
    main()
