"""Exercise private checkpoints on an authorized, unmodified development recording."""

import json
import os
import shutil
import sys
from pathlib import Path

from scripts.rc2.intake import step
from scripts.rc2.media import clip, once, original

from andaaz.inputs import digest
from andaaz.local import LocalLesson, Permit, WordIndex, inspect_input
from andaaz.media import VIDEO, decoded_times
from andaaz.session import STATE, read_state

WORK = Path("artifacts/product/intake")
INBOX = WORK / "data/jobs/intake"


def setup() -> tuple[Path, Permit]:
    src = clip("pasta")
    path = original(src)
    end = inspect_input(path)
    if end != 59125:
        raise ValueError("incorrect shared prefix")
    if any(p.is_symlink() for p in (INBOX, *INBOX.parents)):
        raise ValueError("unexpected sandbox link")
    INBOX.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in ("docs", "scripts", "frontend", "models", "data/sources"):
        link = WORK / name
        if not link.is_symlink():
            link.symlink_to(Path(name).resolve(), target_is_directory=True)
        if link.resolve() != Path(name).resolve():
            raise ValueError("invalid sandbox")
    raw = INBOX / "recording"
    if not raw.exists():
        with path.open("rb") as reader, raw.open("xb") as copy:
            shutil.copyfileobj(reader, copy)
    if raw.is_symlink() or digest(raw) != src.sha256:
        raise ValueError("unaltered original required")
    permit = Permit(
        authority="licensed",
        local_processing=True,
        public_use=False,
        permission_ref=src.review,
        sha256=src.sha256,
        dish="Pasta sauce",
        credit=f"{src.title} by {src.creator} · {src.original} · CC BY-SA 4.0 · {src.license_url} · Private normalized excerpt from 0 to {end} ms, captions and frames.",
    )
    document = INBOX / "permission.json"
    if not document.exists():
        step(WORK, "prepare", "expected permission.json", 2)
        if (INBOX.parent / "private").exists():
            raise ValueError("unguarded job")
    once(document, permit.model_dump_json() + "\n")
    return raw, permit


def exercise(*, online: bool) -> None:
    raw, permit = setup()
    home = INBOX.parent / "private"
    final = home / permit.sha256
    step(WORK, "check", "59125 ms")
    if not final.exists():
        if not online:
            raise ValueError("offline check requires a finished private job")
        step(WORK, "prepare", "Paused.")
        (work,) = home.glob("work-*")
        current = read_state(work, permit)
        print("Transcript checkpoint", digest(work / STATE), flush=True)
        step(WORK, "process", "paused job exists", 2)
        if not current.moments:
            step(WORK, "step", "Cue 1/")
        first = read_state(work, permit)
        if not first.moments:
            raise ValueError("expected a saved cue")
        step(WORK, "status", "Paused.")
        print("Visual checkpoint", digest(work / STATE), flush=True)
        first_receipt = digest(work / "turns-1.json")
        output = step(WORK, "resume", "Ready.")
        if digest(final / "turns-1.json") != first_receipt or "Cue 1/" in output:
            raise ValueError("duplicate completed turn")
    saved = digest(final / "integrity.json")
    step(WORK, "status", "Zero new model calls.")
    step(WORK, "process", "Zero new model calls.")
    result = LocalLesson.model_validate_json((final / "result.json").read_bytes())
    index = WordIndex.model_validate_json((final / "words.json").read_bytes())
    if (
        len(decoded_times(final / VIDEO, result.source.end_ms)) != 1419
        or digest(raw) != permit.sha256
        or digest(original(clip("pasta"))) != permit.sha256
        or saved != digest(final / "integrity.json")
    ):
        raise ValueError("input, duration or seal changed")
    turns = [
        json.loads((final / f"turns-{i}.json").read_bytes())
        for i in range(1, len(result.moments) + 1)
    ]
    print(
        "SDK cycles",
        sum(t["cycles"] for group in turns for t in group),
        "decisions",
        [m.alignment.kind for m in result.moments],
        "word anchors",
        len(index.hits),
    )
    print(
        "1419 decoded PTS verified. Original source",
        permit.sha256,
        "unchanged. Local integrity",
        saved,
    )


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] not in (["run"], ["verify"]):
        raise SystemExit("use run or verify")
    exercise(online=sys.argv[1] == "run")
