"""Opt-in local integration test. Temporary test edits never enter the real review journal."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from andaaz.inputs import digest
from andaaz.local import LocalLesson
from andaaz.review import Edit, Journal, Measurement

DEVELOPMENT = "4c1dd7f9563fcea85c3e5d7f05339ef39b3a8880003965a0edadc2391f468e09"


def export(home: Path, command: str, *, missing: bool = False) -> str:
    call = subprocess.run(
        [sys.executable, "scripts/ingest.py", command],
        cwd=home,
        capture_output=True,
        timeout=95,
        text=True,
    )
    if missing:
        if call.returncode != 2 or "No owner decisions" not in call.stderr:
            raise ValueError("invented a review")
        return ""
    match = re.search(r"data/jobs/lesson-[a-f0-9]{16}\.html", call.stdout)
    if call.returncode or not match or (home / match[0]).stat().st_mode & 0o077:
        raise ValueError("could not create private test copy")
    return match[0]


def exercise(home: Path) -> None:
    fixture = Path("artifacts/product/intake/data/jobs")
    source = fixture / "private" / DEVELOPMENT
    if digest(fixture / "intake" / "recording") != DEVELOPMENT:
        raise ValueError("prepared development intake required")
    jobs = home / "data/jobs"
    local = jobs / "private" / DEVELOPMENT
    shutil.copytree(source, local, symlinks=True)
    shutil.copytree(fixture / "intake", jobs / "intake", symlinks=True)
    for ref in ("scripts", "docs", "frontend", "data/sources"):
        (home / ref).symlink_to(Path(ref).resolve(), target_is_directory=True)
    raw = (local / "result.json").read_bytes()
    journal = Journal(LocalLesson.model_validate_json(raw), jobs / "reviews")
    export(home, "reviewed", missing=True)
    edit = Edit(
        cue=3,
        expected_revision=0,
        request_id=str(uuid4()),
        reviewer="TEST_PRIVATE",
        reason="TEST_ONLY_DO_NOT_EXPORT",
        amount=Measurement(ingredient="tomato", value="1.25", unit="cup"),
    )
    journal.apply(edit)
    confirmed = export(home, "reviewed")
    plain = export(home, "viewer")
    journal.apply(
        edit.model_copy(update={"expected_revision": 1, "request_id": str(uuid4()), "amount": None})
    )
    withdrawn = export(home, "reviewed")
    if plain != export(home, "viewer") or len({plain, confirmed, withdrawn}) != 3:
        raise ValueError("owner and plain exports mixed")
    subprocess.run(
        ["node", str(Path("tests/owner_viewer.mjs").resolve()), plain, confirmed, withdrawn],
        cwd=home,
        timeout=125,
        check=True,
    )
    if (local / "result.json").read_bytes() != raw or (source / "result.json").read_bytes() != raw:
        raise ValueError("mutated result")
    print("Test-only journal. Missing review refused. Plain export and source unchanged.")


if __name__ == "__main__":
    os.umask(0o077)
    with TemporaryDirectory() as scratch:
        exercise(Path(scratch))
