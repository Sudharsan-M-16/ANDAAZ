"""Exactly one authorized acoustic pass, then playback tests on a disposable copy."""

import os
import resource
import subprocess
import sys
from contextlib import chdir, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from scripts import editions, ingest, listen, retire
from scripts.product.intake import WORK
from scripts.product.mixed import copy_file, sandbox
from scripts.rc2.media import clip

from andaaz.inputs import digest
from andaaz.listening import change
from andaaz.privacy import owner_command
from andaaz.retirement import names
from andaaz.session import inventory, private_directory

ROOT = Path("artifacts/product/listen")
POLICY = Path("docs/evaluation/product/listen-protocol.md")


def setup(root: Path) -> Path:
    sandbox(root)
    pasta = clip("pasta")
    with private_directory(WORK), chdir(WORK), redirect_stdout(StringIO()):
        _, permit = ingest.request()
        if (permit.authority, permit.sha256, permit.permission_ref) != (
            "licensed",
            pasta.sha256,
            pasta.review,
        ):
            raise ValueError("different recording")
        job = ingest.verified_job(permit)
        assets = inventory(job, completed=True)
    for name in [*assets, "integrity.json"]:
        copy_file(WORK / job / name, root / job / name)
    for name in ["recording", "permission.json"]:
        copy_file(WORK / ingest.INBOX / name, root / ingest.INBOX / name)
    return listen.HOME / pasta.sha256


def trial(run: bool) -> int:
    start = perf_counter_ns()
    with redirect_stdout(StringIO()):
        permit, book = listen.open_book(False)
        if (book.audio.subject.duration_ms, book.audio.subject.samples) != (59125, 945984):
            raise ValueError("different proxy")
        fresh = False
        if run:
            _, fresh = book.run(listen.load_model)
        row, notes = book.review()
        if notes:
            raise ValueError("unexpected owner notes")
        path = listen.export(permit, book, row)
    elapsed = (perf_counter_ns() - start) // 1000
    print("Pasta development · uncalibrated ·", int(fresh), "new encoder calls")
    print("Runtime", row.runtime, "CPU · model", row.model)
    print("Binding", row.subject.key, "· profile", row.checksum)
    print("PCM", row.subject.pcm, "·", row.subject.samples, "samples")
    listen.show(row, notes)
    print("Private HTML", digest(path), "· bytes", path.stat().st_size)
    print(
        "Verify + analyze or replay + export",
        elapsed,
        "µs · process peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        flush=True,
    )
    return 0


def note(choice: str, expected: str) -> None:
    command = [sys.executable, "-B", "-m", "scripts.listen", "note"]
    result = subprocess.run(
        command, input="1\n" + choice + "\n", text=True, capture_output=True, timeout=20
    )
    if result.returncode or f"owner: {expected}" not in result.stdout:
        raise ValueError("note command failed")


def exercise(root: Path) -> None:
    folder = setup(root)
    for name in names(ROOT / folder):
        copy_file(ROOT / folder / name, root / folder / name)
    with chdir(root):
        if Path.cwd() != root or folder.resolve() != root / folder:
            raise ValueError("must use disposable copy")
        with redirect_stdout(StringIO()):
            permit, book = listen.open_book(False)
            original = editions.project(permit).book().chapter
            row, notes = book.review()
            path = listen.export(permit, book, row)
            audio = ingest.JOBS / permit.sha256 / "speech.wav"
        subprocess.run(
            ["node", "scripts/listen-check.mjs", str(path), str(audio)], timeout=100, check=True
        )
        with redirect_stdout(StringIO()):
            note("3", "uncertain")
            _, history = book.review()
            if history != (change(notes, row, 0, "uncertain"),):
                raise ValueError("incorrect first listening note")
            before = retire.preview()
            note("4", "withdrawn")
            if book.review()[1] != (*history, change(history, row, 0, "withdrawn")):
                raise ValueError("incorrect withdrawal")
            if editions.project(permit).book().chapter != original:
                raise ValueError("sound note changed the archive")
            after = retire.preview()
            target = {item.path.name for item in after.files if item.path.parent == folder}
            if (
                before.confirmation == after.confirmation
                or target != set(names(folder))
                or len(target) != 6 + int(f"listen-{row.checksum}.html" in target)
                or path.name not in target
            ):
                raise ValueError("unmanaged listening artifacts")
            if owner_command(lambda: retire.apply(after.confirmation), exclusive=True) != len(
                after.files
            ):
                raise ValueError("partial test withdrawal")
            if folder.exists() or path.exists():
                raise ValueError("sound derivative remains")
            try:
                book.review()
            except ValueError as exc:
                if "withdrawn" not in str(exc):
                    raise
            else:
                raise ValueError("read after retirement")
    print(
        f"Disposable notes · original chapter unchanged · {len(target)}/{len(target)} managed files withdrawn · reuse refused"
    )


def main() -> None:
    os.umask(0o077)
    if digest(POLICY) != "fb823877b21c3144dabbef71149dfaff9d1b3ccf86d3a68a259fb0d976367006":
        raise ValueError("changed sound policy")
    if sys.argv[1:] not in (["run"], ["replay"]):
        raise ValueError("choose run or replay")
    run = sys.argv[1] == "run"
    folder = setup(ROOT)
    with chdir(ROOT):
        if owner_command(lambda: trial(run)):
            raise ValueError("private listening pass failed")
    if not run:
        before = inventory(ROOT / folder)
        with TemporaryDirectory() as temp:
            exercise(Path(temp).resolve(strict=True))
        if before != inventory(ROOT / folder):
            raise ValueError("source job mutated")


if __name__ == "__main__":
    main()
