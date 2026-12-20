"""Exercise the real private owner CLI on one previously uncatalogued original."""

import json
import os
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

from andaaz.inputs import digest
from andaaz.local import Permit
from andaaz.media import decoded_times, transcode

from .media import BASE, clip, once, original


def shared_length(video: str, audio: str) -> int:
    """Length of the shared whole-frame prefix for zero-starting streams."""
    if not all(re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,9})?", s) for s in (video, audio)):
        raise ValueError("invalid duration")
    seconds = min(Fraction(video), Fraction(audio))
    if not 30 <= seconds <= 180:
        raise ValueError("shared duration outside intake limit")
    return int(seconds * 24) * 1000 // 24


def prefix(path: Path, out: Path) -> int:
    """Copy only the common part of this reviewed recording. Never pad the end."""
    metadata = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-show_entries",
            "stream=codec_type,start_time,duration",
            "-of",
            "json",
            str(path),
        ],
        timeout=15,
    )
    streams = json.loads(metadata)["streams"]
    if len(streams) != 2 or any(s["start_time"] != "0.000000" for s in streams):
        raise ValueError("expected two zero-start tracks")
    durations = {s["codec_type"]: s["duration"] for s in streams}
    length = shared_length(durations["video"], durations["audio"])
    print("Stream seconds", durations, "· shared prefix", length, "ms", flush=True)
    if out.is_symlink():
        raise ValueError("unexpected link")
    if not out.exists():
        temp = out.with_suffix(".mp4")
        transcode(
            path,
            temp,
            0,
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-t",
            f"{length}ms",
            "-vf",
            "fps=24:start_time=0",
            "-c:v",
            "libx264",
            "-crf",
            "12",
            "-threads",
            "2",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "48000",
        )
        temp.rename(out)
        once(out.with_suffix(".sha256"), digest(out) + "\n")
    seal = out.with_suffix(".sha256")
    if seal.is_symlink() or seal.read_text().strip() != digest(out):
        raise ValueError("changed derivative")
    print("Decoded frames", len(decoded_times(out, length)), "· input SHA-256", digest(out))
    return length


def step(root: Path, action: str, marker: str, code: int = 0) -> str:
    process = subprocess.run(
        [sys.executable, "scripts/ingest.py", action],
        cwd=root,
        stdin=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
        stdout=subprocess.PIPE,
        timeout=600,
        check=False,
        text=True,
    )
    print(process.stdout, end="", flush=True)
    if process.returncode != code or marker not in process.stdout:
        raise ValueError(f"unexpected {action} outcome ({process.returncode})")
    return process.stdout


def run() -> None:
    os.umask(0o077)
    source = clip("pasta")
    path = original(source)
    work = BASE / "intake-common"
    if work.is_symlink():
        raise ValueError("unexpected sandbox")
    inbox = work / "data/jobs/intake"
    inbox.mkdir(parents=True, exist_ok=True)
    for directory in ("docs", "scripts", "frontend", "models", "data/sources"):
        link = work / directory
        if not link.is_symlink():
            link.symlink_to(Path(directory).resolve(), target_is_directory=True)
        if link.resolve() != Path(directory).resolve():
            raise ValueError("untrusted sandbox")
    recording = inbox / "recording"
    length = prefix(path, recording)
    submitted = digest(recording)
    authority = inbox / "permission.json"
    if not authority.exists():
        step(work, "process", "expected permission.json", 2)
        if (inbox.parent / "private").exists():
            raise ValueError("created a job without authorization")
    permit = Permit(
        authority="licensed",
        local_processing=True,
        public_use=False,
        permission_ref=source.review,
        sha256=submitted,
        dish="Pasta sauce",
        credit=f"{source.title} by {source.creator} · {source.original} · CC BY-SA 4.0 · {source.license_url} · Private normalized excerpt from 0 to {length} ms, captions and frames.",
    )
    once(authority, permit.model_dump_json() + "\n")
    step(work, "check", "Authorized for local processing")
    target = inbox.parent / "private" / submitted
    if not target.is_dir():
        step(work, "process", "Ready. Run make local-viewer.")
    sealed = digest(target / "integrity.json")
    step(work, "process", "Zero new model calls.")
    step(work, "smoke", "Altered embedded video rejected")
    if (
        digest(target / "integrity.json") != sealed
        or digest(recording) != submitted
        or digest(path) != source.sha256
    ):
        raise ValueError("unexpected source or result mutation")
    print("Verified unchanged original and sealed job", sealed)


if __name__ == "__main__":
    run()
