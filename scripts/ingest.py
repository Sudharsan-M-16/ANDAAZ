"""Execute one authorized local recording. No public export path or cloud fallback."""

import argparse
import asyncio
import fcntl
import json
import os
import subprocess
import sys
from pathlib import Path
from time import monotonic
from uuid import uuid4

from pydantic import TypeAdapter, ValidationError

from andaaz.alignment import parse_answer, select, unique_fields
from andaaz.cache import fingerprint, load
from andaaz.contracts import Moment, Unavailable, Visual
from andaaz.evidence import Result, detect, truncated
from andaaz.inputs import digest, speech_model
from andaaz.local import (
    LocalLesson,
    LocalSource,
    Permit,
    authorize,
    complete_ms,
    frames,
    inspect_input,
    normalize,
    speech,
)
from andaaz.media import VIDEO, frame_path
from andaaz.pipeline import SNAPSHOT, captions
from andaaz.proof import check_turn, verify_provider
from andaaz.strands_local import StrandsLocal, Turn

INBOX = Path("data/jobs/intake")
JOBS = Path("data/jobs/private")


def request() -> tuple[Path, Permit]:
    if any(
        component.is_symlink() for component in (INBOX, JOBS, INBOX.parent, INBOX.parent.parent)
    ):
        raise ValueError("linked local directories are not permitted")
    document = INBOX / "permission.json"
    if document.is_symlink() or not document.is_file() or document.stat().st_size > 16384:
        raise ValueError("expected permission.json")
    permit = Permit.model_validate(
        json.loads(document.read_bytes(), object_pairs_hook=unique_fields)
    )
    path = INBOX / "recording"
    authorize(path, permit)
    return path, permit


async def run(path: Path, permit: Permit, folder: Path) -> None:
    authorize(path, permit)
    start = monotonic()
    duration = complete_ms(inspect_input(path))
    source = LocalSource(
        sha256=permit.sha256, dish=permit.dish, end_ms=duration, credit=permit.credit
    )
    speech_model()
    provider = StrandsLocal()
    verify_provider(provider.info)
    if provider.info != Result.model_validate_json(SNAPSHOT.read_bytes()).provider:
        raise ValueError("local model differs from reviewed provider")
    folder.mkdir(parents=True, mode=0o700, exist_ok=False)
    (folder / "permission.json").write_text(permit.model_dump_json())
    print("Preparing private video and verifying every decoded timestamp", flush=True)
    grid = normalize(path, folder, source)
    ready = monotonic()
    print(f"Video frames={len(grid)}. Transcribing on CPU.", flush=True)
    transcript = speech(folder, source)
    (folder / "transcript.json").write_text(transcript.model_dump_json())
    (folder / "captions.vtt").write_text(captions(transcript, 0))
    heard = monotonic()
    steps = detect(transcript)
    print(
        f"Timed lines={len(transcript.utterances)} cues={len(steps)} truncated={truncated(transcript)}",
        flush=True,
    )
    moments: list[Moment] = []
    for i, step in enumerate(steps, 1):
        line = transcript.utterances[step.utterance_index]
        candidates = frames(folder, source, line, grid)
        before = len(provider.turns)
        answer, key, attempts = await select(provider, folder, line, candidates)
        turns = provider.turns[before:]
        (folder / f"turns-{i}.json").write_text(json.dumps([t.model_dump() for t in turns]))
        if not 1 <= attempts <= 2 or len(turns) != attempts:
            raise ValueError("missing invocation evidence")
        if not isinstance(answer, Unavailable):
            raw = load(folder / f"vision-{key}.json")
            if raw is None:
                raise ValueError("missing model record")
            check_turn(turns[-1], line, candidates, raw)
        moments.append(
            Moment(
                cue=step.cue,
                utterance_index=step.utterance_index,
                amounts=step.amounts,
                candidates=candidates,
                alignment=answer,
            )
        )
        print(f"Cue {i} · Strands invocations={attempts} · {answer.kind}", flush=True)
    result = LocalLesson(
        source=source,
        video_sha256=digest(folder / VIDEO),
        provider=provider.info,
        transcript=transcript,
        moments=tuple(moments),
    )
    if request() != (path, permit):
        raise ValueError("intake authorization changed")
    saved = folder / "result.json"
    saved.write_text(result.model_dump_json())
    (folder / "integrity.json").write_text(
        json.dumps({f.name: digest(f) for f in sorted(folder.iterdir())})
    )
    end = monotonic()
    print(
        f"Selected={sum(isinstance(m.alignment, Visual) for m in moments)} "
        f"abstained={sum(m.alignment.kind == 'abstain' for m in moments)} "
        f"unavailable={sum(isinstance(m.alignment, Unavailable) for m in moments)}"
    )
    print(
        f"Seconds · media {ready - start:.3f} · ASR {heard - ready:.3f} · alignment and assembly {end - heard:.3f}"
    )
    if any(isinstance(m.alignment, Unavailable) for m in moments):
        raise ValueError("incomplete inference")


def existing() -> Path:
    _, permit = request()
    folder = JOBS / permit.sha256
    if folder.is_symlink() or any(f.is_symlink() or not f.is_file() for f in folder.iterdir()):
        raise ValueError("unexpected local assets")
    raw = (folder / "permission.json").read_bytes()
    if Permit.model_validate_json(raw) != permit:
        raise ValueError("authorization has changed")
    seal = folder / "integrity.json"
    expected = json.loads(seal.read_bytes(), object_pairs_hook=unique_fields)
    actual = {
        f.name: digest(f) for f in folder.iterdir() if f.is_file() and f.name != "integrity.json"
    }
    if actual != expected:
        raise ValueError("local lesson has changed")
    result = LocalLesson.model_validate_json((folder / "result.json").read_bytes())
    if (
        result.source.sha256 != permit.sha256
        or result.video_sha256 != digest(folder / VIDEO)
        or result.source.dish != permit.dish
        or result.source.credit != permit.credit
        or result.provider != Result.model_validate_json(SNAPSHOT.read_bytes()).provider
        or (folder / "captions.vtt").read_text() != captions(result.transcript, 0)
    ):
        raise ValueError("incorrect recording")
    calls = milliseconds = 0
    for i, moment in enumerate(result.moments, 1):
        line = result.transcript.utterances[moment.utterance_index]
        for s in moment.candidates:
            if digest(frame_path(folder, s.at_ms)) != s.sha256:
                raise ValueError("private frame changed")
        turns = TypeAdapter(list[Turn]).validate_json((folder / f"turns-{i}.json").read_bytes())
        key = fingerprint(
            result.provider.model_dump(),
            line.model_dump(),
            [s.model_dump() for s in moment.candidates],
        )
        raw = load(folder / f"vision-{key}.json")
        if not 1 <= len(turns) <= 2 or raw is None or parse_answer(raw) != moment.alignment:
            raise ValueError("missing SDK decision")
        check_turn(turns[-1], line, moment.candidates, raw)
        calls += len(turns)
        milliseconds += sum(t.elapsed_ms for t in turns)
    print(
        f"Recorded · {result.provider.route} · {result.provider.model} · {len(result.transcript.utterances)} lines · {len(result.moments)} cues · {calls} invocations · {milliseconds} ms in SDK"
    )
    return folder


def process(path: Path, permit: Permit) -> None:
    JOBS.mkdir(mode=0o700, exist_ok=True)
    with (JOBS / ".lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        folder = JOBS / permit.sha256
        if folder.exists():
            existing()
            print("Already processed. Verified saved output. Zero new model calls.")
            return
        for previous in JOBS.glob("work-*"):
            if previous.is_symlink():
                raise ValueError("unexpected job link")
            old = previous / "permission.json"
            if (
                old.is_file()
                and (previous / "transcript.json").exists()
                and Permit.model_validate_json(old.read_bytes()).sha256 == permit.sha256
            ):
                raise ValueError("unfinished job needs review")
        stage = JOBS / ("work-" + str(uuid4()))
        print("Checkpoint", stage.name, flush=True)
        asyncio.run(run(path, permit, stage))
        stage.rename(folder)
        print("Ready. Run make local-viewer.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["check", "process", "viewer", "smoke"])
    args = parser.parse_args()
    os.umask(0o077)
    try:
        path, permit = request()
        if args.command == "check":
            print(f"Authorized for local processing · {inspect_input(path)} ms")
        elif args.command == "viewer":
            subprocess.run(["node", "scripts/private.mjs", str(existing())], check=True, timeout=90)
        elif args.command == "smoke":
            subprocess.run(
                ["node", "scripts/private.mjs", str(existing()), "--check"], check=True, timeout=120
            )
        else:
            process(path, permit)
    except (ValueError, OSError, subprocess.SubprocessError, RuntimeError) as error:
        if isinstance(error, ValidationError):
            detail = "Input or evidence contract invalid"
        elif isinstance(error, ValueError):
            fixed = {
                "unfinished job needs review",
                "held-out source is locked",
                "expected permission.json",
                "input identity mismatch",
                "expected 30 to 180 seconds",
                "no audible signal",
                "expected regular input up to 100 MB",
                "incomplete inference",
                "local lesson has changed",
                "authorization has changed",
                "could not inspect the recording",
            }
            detail = str(error) if str(error) in fixed else "Input or evidence check failed"
        else:
            detail = type(error).__name__
        print(
            detail
            + ". Check authorization, recording, weights and loopback provider. See docs/private.md.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
