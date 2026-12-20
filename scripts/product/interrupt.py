"""Stop the private CLI on disposable copies of one registered development job."""

import os
import signal
import subprocess
import sys
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

from scripts import ingest
from scripts.product.intake import WORK
from scripts.product.mixed import copy_file, sandbox
from scripts.rc2.media import clip

from andaaz.contracts import Sample, Utterance
from andaaz.inputs import digest
from andaaz.local import LocalSource, Permit, frames
from andaaz.privacy import owner_command
from andaaz.session import STATE, inventory, read_state, save_new, write_state

BASE = Path("artifacts/product")
FIRST_FRAME = "SIGINT"
SECOND_FRAME = "SIGTERM"
CRASH = 86


def stop_worker() -> int:
    """Inject a real signal or process exit at the selected durable boundary."""
    root = Path.cwd()
    if (
        not root.name.startswith("interrupt-")
        or root.parent != Path(__file__).resolve().parents[2] / BASE
    ):
        raise ValueError("disposable checkpoint required")
    point = sys.argv[1]
    sys.argv = ["ingest.py", "resume"]

    def interrupted(
        folder: Path, source: LocalSource, line: Utterance, times: frozenset[int]
    ) -> tuple[Sample, ...]:
        samples = frames(folder, source, line, times)
        signal.raise_signal(signal.SIGINT if point == FIRST_FRAME else signal.SIGTERM)
        return samples

    def cut(folder: Path, name: str, data: bytes) -> None:
        save_new(folder, name, data)
        if name == point:
            os._exit(CRASH)

    with (
        patch.object(ingest, "frames", interrupted),
        patch.object(ingest, "save_new", cut),
        patch.object(ingest, "StrandsLocal", side_effect=AssertionError("unexpected vision call")),
        patch.object(
            ingest, "speech_with_clocks", side_effect=AssertionError("unexpected ASR call")
        ),
    ):
        return owner_command(ingest.main)


def command(root: Path, action: str, marker: str, code: int = 0) -> None:
    args = (
        ["scripts/ingest.py", action]
        if action in ("status", "resume", "process")
        else [
            "-c",
            "from scripts.product.interrupt import stop_worker; raise SystemExit(stop_worker())",
            action,
        ]
    )
    p = subprocess.run(
        [sys.executable, *args],
        cwd=root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if p.returncode != code or marker not in p.stdout + p.stderr:
        raise RuntimeError(f"unexpected {action} outcome ({p.returncode})")


def exercise(source: Path, permit: Permit, point: str) -> None:
    start = perf_counter()
    with TemporaryDirectory(prefix="interrupt-", dir=BASE) as tmp:
        root = Path(tmp).resolve()
        sandbox(root)
        for name in ("permission.json", "recording"):
            copy_file(WORK / ingest.INBOX / name, root / ingest.INBOX / name)
        stage = root / ingest.JOBS / ("work-" + str(uuid4()))
        final = root / ingest.JOBS / permit.sha256
        state = read_state(source, permit, completed=True)
        pause = point in (FIRST_FRAME, SECOND_FRAME)
        for name in state.hashes:
            if pause and name.startswith(("turns-", "vision-", "frame-")):
                continue
            copy_file(source / name, stage / name)
        if pause:
            before = state.model_copy(update={"moments": (), "hashes": inventory(stage)})
            write_state(stage, before)
            command(root, point, "Paused.")
            after = read_state(stage, permit)
            command(root, "status", "saved=0")
            if after.moments or final.exists() or len(after.hashes) != len(before.hashes) + 3:
                raise ValueError("unbound pause")
            if any(state.hashes.get(k) != v for k, v in after.hashes.items()):
                raise ValueError("paused frames changed")
            print(point, "verified new images=3 saved cues=0 model calls=0")
            return

        copy_file(source / STATE, stage / STATE)
        command(root, point, "saved=4", CRASH)
        if (stage / "integrity.json").exists() != (point == "integrity.json"):
            raise ValueError("missed crash boundary")
        recorded = inventory(stage, completed=True)
        command(root, "status", "Finalization interrupted.")
        command(root, "process", "paused job exists", 2)
        if final.exists() or recorded != inventory(stage, completed=True):
            raise ValueError("read-only status changed work")
        command(root, "resume", "Ready.")
        command(root, "resume", "Zero new model calls.")
        if (
            stage.exists()
            or inventory(source) != inventory(final)
            or digest(source / STATE) != digest(final / STATE)
        ):
            raise ValueError("recovered job differs from the original")
        print(
            point,
            f"abrupt exit={CRASH} all {len(recorded) + 1} files byte-identical calls=0 {perf_counter() - start:.3f} s",
        )


def main() -> None:
    os.umask(0o077)
    approved = clip("pasta")
    with chdir(WORK):
        _, permit = ingest.request()
        if permit.sha256 != approved.sha256 or permit.permission_ref != approved.review:
            raise ValueError("licensed development job required")
        source = ingest.verified_job(permit).resolve()
    initial = inventory(source, completed=True)
    for point in (FIRST_FRAME, SECOND_FRAME, "result.json", "integrity.json"):
        exercise(source, permit, point)
    if initial != inventory(source, completed=True):
        raise ValueError("original modified")
    print(
        "Unchanged source and four existing SDK turns. Two signals, two simulated power losses. No inference."
    )


if __name__ == "__main__":
    main()
