"""Preview and explicitly withdraw one local recording. No path or glob arguments."""

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from scripts import cards, dictate, editions, frames, ingest, library, statements, vault

from andaaz import selection_store
from andaaz.cache import fingerprint
from andaaz.dictation import Choice, Response
from andaaz.editions import Binding, Editions
from andaaz.local import LocalLesson, Permit
from andaaz.privacy import JOBS, WITHDRAWN, owner_command, private_directory
from andaaz.retirement import HTML_LIMIT, File, identity, names, recording_keys, working_files
from andaaz.review import Journal
from andaaz.session import checked_file
from andaaz.vault import MAX_PACK

JOB_FILES = (
    r"(?:clip\.webm|speech\.wav|captions\.vtt|frame-[0-9]{1,6}\.jpg|"
    r"(?:permission|transcript|asr-run|speech-screen|words|clocks|result|checkpoint|audio-gaps|integrity|"
    r"turns-[1-9]|vision-[0-9a-f]{64})\.json)"
)


class Partial(RuntimeError):
    """Withdrawal started. Some local derivatives may still exist."""

    def __init__(self, remaining: int, unchecked: int) -> None:
        super().__init__(f"DELETE_PARTIAL · {remaining} remaining, {unchecked} unchecked.")


@dataclass(frozen=True)
class Plan:
    source: str
    permission: File
    files: tuple[File, ...]
    directories: tuple[Path, ...]

    @property
    def confirmation(self) -> str:
        prefix = "REMOVE SHARED " if any(f.recordings > 1 for f in self.files) else "REMOVE "
        rows = [asdict(f) | {"path": str(f.path)} for f in (self.permission, *self.files)]
        return prefix + fingerprint(
            "withdrawal-1", self.source, rows, [str(d) for d in self.directories]
        )


def _outputs(key: str) -> Iterator[File]:
    for folder in (JOBS, library.OUTPUT, vault.BACKUPS):
        for name in names(folder):
            if folder == JOBS:
                if not name.startswith("lesson-"):
                    continue
                pattern = r"lesson-[0-9a-f]{16}\.html"
            elif name == ".lock":
                continue
            else:
                pattern = r"library-[0-9a-f]{64}\." + (
                    "html" if folder == library.OUTPUT else "andaaz"
                )
            if not re.fullmatch(pattern, name):
                raise ValueError("unrecognized playback file")
            f, data = identity(folder / name, MAX_PACK if folder == vault.BACKUPS else HTML_LIMIT)
            keys = recording_keys(f, data)
            if key in keys:
                yield replace(f, recordings=len(keys))


def _edits(db: Editions) -> Iterator[tuple[Path, str]]:
    if db.folder.name in names(db.folder.parent):
        if ".lock" not in names(db.folder):
            raise ValueError("missing history lock")
        db.read()
        yield db.folder, r"(?:\.lock|[0-9]{3}\.json)"


def _manual(permit: Permit) -> Iterator[tuple[Path, str]]:
    if permit.sha256 not in names(editions.MANUAL):
        return
    meta = editions.recorded(permit)
    yield (
        editions.MANUAL / permit.sha256,
        r"(?:media\.json|clip\.webm|speech\.wav|audio-gaps\.json|proxy\.mp4)",
    )
    b = Binding(
        source=permit.sha256,
        proxy=meta.video,
        permission=fingerprint(permit.model_dump()),
        length_ms=meta.end_ms,
        audio=meta.audible,
        base=None,
    )
    yield from _edits(Editions(editions.HISTORY, b, 0))
    if not meta.audible:
        return
    known = names(dictate.DRAFTS)
    for variant in ("small", "large-v3", "indic"):
        for hint in ("hi", "ta") if variant == "indic" else ("auto", "en", "hi", "ta"):
            choice = Choice(variant=variant, hint=hint)
            db = dictate.plan(meta, choice)
            if db.home.name not in known:
                continue
            if ".lock" not in names(db.home):
                raise ValueError("missing draft lock")
            receipt = db.saved()
            yield db.home, r"(?:\.lock|reserved-[12]|response-[12]\.json)"
            if isinstance(receipt.result, Response) and receipt.result.retained():
                chapter = receipt.chapter(permit)
                binding = b.model_copy(update={"base": chapter.speech})
                yield from _edits(Editions(editions.HISTORY, binding, len(chapter.quotes)))


def _work(permit: Permit) -> Iterator[tuple[Path, str]]:
    for name in names(ingest.JOBS):
        if not name.startswith("work-"):
            continue
        if not re.fullmatch(r"work-[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", name):
            raise ValueError("unrecognized unfinished job")
        path = ingest.JOBS / name
        previous = Permit.model_validate_json(checked_file(path / "permission.json", 16384))
        if previous.sha256 == permit.sha256:
            if previous != permit:
                raise ValueError("changed working permission")
            yield path, JOB_FILES


def preview() -> Plan:
    _, permit = ingest.request()
    authorization = identity(ingest.INBOX / "permission.json", 16384)[0]
    files = list(_outputs(permit.sha256))
    folders = dict(_work(permit))
    if permit.sha256 in names(ingest.JOBS):
        p = editions.project(permit)
        folder = ingest.JOBS / permit.sha256
        folders[folder] = JOB_FILES
        folders.update(_edits(p.edits))
        lesson = LocalLesson.model_validate_json(checked_file(folder / "result.json"))
        journal = Journal(lesson, JOBS / "reviews")
        if journal.path.name in names(journal.path.parent):
            journal.snapshot()
            files.append(identity(journal.path, 4_000_000)[0])
    folders.update(_manual(permit))
    if permit.sha256 in names(statements.HOME):
        folders[statements.HOME / permit.sha256] = statements.FILES
    if permit.sha256 in names(frames.HOME):
        folders[frames.HOME / permit.sha256] = frames.FILES
    if permit.sha256 in names(cards.HOME):
        folders[cards.HOME / permit.sha256] = cards.FILES
    if permit.sha256 in names(selection_store.HOME):
        folders[selection_store.HOME / permit.sha256] = selection_store.FILES
    sounds = JOBS / "listening"
    if permit.sha256 in names(sounds):
        folders[sounds / permit.sha256] = (
            r"(?:\.lock|reserved-[12]|response-[12]\.json|note-[0-9]{3}\.json|listen-[0-9a-f]{64}(?:-v2)?\.html)"
        )
    for path, pattern in sorted(folders.items()):
        files.extend(working_files(path, pattern))
    if len(files) > 2048 or len({f.path for f in files}) != len(files):
        raise ValueError("invalid removal scope")
    if ingest.request()[1] != permit or identity(authorization.path, 16384)[0] != authorization:
        raise ValueError("authorization changed during preview")
    return Plan(permit.sha256, authorization, tuple(files), tuple(sorted(folders)))


def _remove(f: File) -> None:
    with private_directory(f.path.parent) as parent:
        actual = identity(f.path, HTML_LIMIT)[0]
        if actual != replace(f, recordings=1):
            raise ValueError("changed target")
        current = os.stat(f.path.name, dir_fd=parent, follow_symlinks=False)
        if (current.st_dev, current.st_ino, current.st_ctime_ns) != (
            f.device,
            f.inode,
            f.changed_ns,
        ):
            raise ValueError("displaced target")
        os.unlink(f.path.name, dir_fd=parent)
        os.fsync(parent)


def check_remaining(plan: Plan) -> tuple[int, int]:
    """Read only the confirmed targets. Count unreadable locations separately."""
    present = unchecked = 0
    for path in [*(f.path for f in plan.files), *plan.directories]:
        try:
            with private_directory(path.parent) as parent:
                os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            unchecked += 1
        else:
            present += 1
    return present, unchecked


def apply(confirmation: str) -> int:
    """Rebuild after the owner prompt. Never accept a caller's list of paths."""
    plan = preview()
    if confirmation != plan.confirmation:
        raise ValueError("stale or missing confirmation")
    with private_directory(WITHDRAWN, create=True) as home:
        fd = os.open(
            plan.source, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=home
        )
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(confirmation.encode())
                stream.flush()
                os.fsync(stream.fileno())
            os.fsync(home)
            with private_directory(JOBS) as parent:
                os.fsync(parent)
            for f in plan.files:
                _remove(f)
            for path in plan.directories:
                with private_directory(path.parent) as parent:
                    os.rmdir(path.name, dir_fd=parent)
                    os.fsync(parent)
            os.stat(plan.source, dir_fd=home, follow_symlinks=False)
            counts = check_remaining(plan)
            if any(counts):
                raise Partial(*counts)
        except (OSError, ValueError, KeyboardInterrupt) as exc:
            raise Partial(*check_remaining(plan)) from exc
    return len(plan.files)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("preview", "apply"))
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.operation == "preview":
            plan = preview()
            print("Preview only. Block source", plan.source)
            for f in plan.files:
                print(f.path, f.size, "bytes", f.recordings, "recording(s)")
            print(
                "Remove",
                len(plan.files),
                "managed files. Keep original, intake and collection inputs.",
            )
            if any(f.recordings > 1 for f in plan.files):
                print(
                    "Shared files will be removed in full, including their other playback chapters."
                )
            print("Review other devices separately. To proceed use make retirement-apply and enter")
            print(plan.confirmation)
        else:
            count = apply(input("Enter the full confirmation from your reviewed preview > "))
            print("Source withdrawn. Verified absent", count, "managed files. Check other copies.")
        return 0
    except Partial as exc:
        print(
            exc,
            "Partial withdrawal. Stop and check local files and marker before further action.",
            file=sys.stderr,
        )
        return 3
    except (OSError, ValueError, EOFError, KeyError, subprocess.SubprocessError, RecursionError):
        print(
            "Stopped before withdrawal. Check the preview, permissions and derived files.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(owner_command(main, exclusive=True))
