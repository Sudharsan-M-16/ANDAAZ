"""Execute one authorized local recording. No public export path or cloud fallback."""

import argparse
import asyncio
import json
import os
import signal
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, TypeAdapter, ValidationError

from andaaz import audibility
from andaaz.alignment import parse_answer, select
from andaaz.allowance import Allowance, BudgetError, identity
from andaaz.cache import fingerprint, load
from andaaz.contracts import (
    Asr,
    Digest,
    Moment,
    ProviderInfo,
    Record,
    Transcript,
    Unavailable,
    Visual,
)
from andaaz.evidence import Result, detect, sample_times, truncated
from andaaz.inputs import digest, speech_model
from andaaz.local import (
    Clocks,
    InvalidMedia,
    LocalLesson,
    LocalSource,
    NoSpeech,
    Permit,
    WordIndex,
    authorize,
    frames,
    inspect_input,
    normalize,
    speech_with_clocks,
)
from andaaz.media import AUDIO, VIDEO, frame_path
from andaaz.metered import Guarded, Lease, processing
from andaaz.pipeline import SNAPSHOT, captions
from andaaz.privacy import private_directory
from andaaz.private_media import decoded_times
from andaaz.proof import check_turn, sha, verify_provider
from andaaz.review import Journal
from andaaz.session import (
    STATE,
    Prepared,
    Progress,
    StageTimes,
    checked_bytes,
    checked_file,
    inventory,
    lock_job,
    read_state,
    read_work,
    save_new,
    write_state,
)
from andaaz.speech import pcm
from andaaz.strands_local import MAX_TOKENS, StrandsLocal, Turn
from andaaz.subprocesses import bounded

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
    permit = Permit.model_validate_json(checked_file(document, 16384))
    path = INBOX / "recording"
    authorize(path, permit)
    return path, permit


CLOCKS = TypeAdapter(Clocks)
_pause_requested = False


class SpeechRun(Record):
    """New English jobs only. Earlier timings are unknown and never backfilled."""

    version: Literal["private-english-1"] = "private-english-1"
    runtime_ms: int = Field(ge=0)
    provenance: Asr
    proxy_sha256: Digest
    transcript_sha256: Digest
    clocks_sha256: Digest
    language: Literal["en"] = "en"
    device: Literal["cpu"] = "cpu"
    compute_type: Literal["int8"] = "int8"
    cpu_threads: Literal[6] = 6
    word_timestamps: Literal[True] = True
    condition_on_previous_text: Literal[True] = True
    beam_size: Literal[5] = 5
    temperature: Literal[0] = 0
    voice_gate: Literal["whole recording"] = "whole recording"
    screen_sha256: Digest | None = Field(default=None, exclude_if=lambda value: value is None)


def _pause(*_: object) -> None:
    global _pause_requested
    _pause_requested = True


def verified_screen(folder: Path, source: LocalSource) -> audibility.Screen:
    """Replay acoustic decisions on the original waveform without running ASR."""
    report = audibility.Screen.model_validate_json(checked_file(folder / audibility.FILE))
    report.verify(
        pcm(folder / AUDIO, source.end_ms),
        source.sha256,
        digest(folder / VIDEO),
        digest(folder / AUDIO),
        source.end_ms,
    )
    return report


def _validate_speech(folder: Path, source: LocalSource, *, indexed: bool) -> Transcript:
    transcript = Transcript.model_validate_json(checked_file(folder / "transcript.json"))
    if (
        transcript.source_sha256 != source.sha256
        or not isinstance(transcript.provenance, Asr)
        or transcript.provenance.audio_sha256 != digest(folder / AUDIO)
        or transcript.utterances[-1].end_ms > source.end_ms
        or (folder / "captions.vtt").read_text() != captions(transcript, 0)
    ):
        raise ValueError("incorrect transcript")
    if indexed:
        clocks = CLOCKS.validate_json(checked_file(folder / "clocks.json"))
        index = WordIndex.model_validate_json(checked_file(folder / "words.json"))
        index.verify(transcript, clocks)
        path = folder / "asr-run.json"
        if path.exists() or path.is_symlink():
            info = SpeechRun.model_validate_json(checked_file(path, 16384))
            if (
                info.provenance != transcript.provenance
                or info.proxy_sha256 != digest(folder / VIDEO)
                or info.transcript_sha256 != digest(folder / "transcript.json")
                or info.clocks_sha256 != digest(folder / "clocks.json")
            ):
                raise ValueError("unbound speech receipt")
            screen = folder / audibility.FILE
            if info.screen_sha256 is not None:
                if (
                    digest(screen) != info.screen_sha256
                    or verified_screen(folder, source).retained() != transcript
                ):
                    raise ValueError("changed speech screen")
            elif screen.exists():
                raise ValueError("missing acoustic receipt")
        elif (folder / audibility.FILE).exists():
            raise ValueError("unbound speech screen")
    return transcript


def _elapsed(start: float) -> int:
    return round((monotonic() - start) * 1000)


def _verify_calls(
    folder: Path, provider: ProviderInfo, transcript: Transcript, moments: tuple[Moment, ...]
) -> list[Turn]:
    calls: list[Turn] = []
    steps = detect(transcript)
    if len(moments) > len(steps):
        raise ValueError("too many saved decisions")
    for i, moment in enumerate(moments, 1):
        step = steps[i - 1]
        line = transcript.utterances[step.utterance_index]
        if (moment.cue, moment.utterance_index, moment.amounts) != (
            step.cue,
            step.utterance_index,
            step.amounts,
        ) or tuple((s.frame_id, s.at_ms) for s in moment.candidates) != sample_times(line, 0):
            raise ValueError("mismatched saved cue")
        for s in moment.candidates:
            if (
                s.source_sha256 != transcript.source_sha256
                or digest(frame_path(folder, s.at_ms)) != s.sha256
            ):
                raise ValueError("private frame changed")
        turns = TypeAdapter(list[Turn]).validate_json(
            checked_file(folder / f"turns-{i}.json", 16384)
        )
        key = fingerprint(
            provider.model_dump(), line.model_dump(), [s.model_dump() for s in moment.candidates]
        )
        raw = load(folder / f"vision-{key}.json")
        if not 1 <= len(turns) <= 2 or raw is None or parse_answer(raw) != moment.alignment:
            raise ValueError("missing SDK decision")
        for turn in turns:
            if (
                turn.quote_sha256 != sha(line.text)
                or turn.image_sha256 != tuple(s.sha256 for s in moment.candidates)
                or turn.cycles > 1
                or (turn.output_tokens or 0) > MAX_TOKENS
                or turn.agent != "strands.agent.agent.Agent"
                or turn.adapter != "strands.models.ollama.OllamaModel"
            ):
                raise ValueError("displaced invocation")
        check_turn(turns[-1], line, moment.candidates, raw)
        calls.extend(turns)
    return calls


def _start(path: Path, permit: Permit, folder: Path, provider: ProviderInfo) -> Prepared:
    start = monotonic()
    source = LocalSource(
        sha256=permit.sha256, dish=permit.dish, end_ms=inspect_input(path), credit=permit.credit
    )
    folder.mkdir(mode=0o700)
    save_new(folder, "permission.json", permit.model_dump_json().encode())
    print("Preparing private video and verifying every decoded timestamp", flush=True)
    grid = normalize(path, folder, source)
    if request() != (path, permit):
        raise ValueError("authorization has changed")
    hashes = inventory(folder)
    if set(hashes) - {"audio-gaps.json"} != {AUDIO, VIDEO, "permission.json"}:
        raise ValueError("checkpoint content changed")
    state = Prepared(
        version="private-media-v1",
        source=source,
        provider=provider,
        hashes=hashes,
        pending=False,
        media_ms=_elapsed(start),
    )
    write_state(folder, state)
    print(f"Video frames={len(grid)} · media {monotonic() - start:.3f} s", flush=True)
    return state


def _inspect_speech(
    folder: Path, ready: Prepared, samples: audibility.Signal, quiet: bool
) -> tuple[audibility.Screen, Clocks]:
    identity = (ready.source.sha256, ready.hashes[VIDEO], ready.hashes[AUDIO], ready.source.end_ms)
    if quiet:
        return audibility.inspect_lines(samples, *identity, None), ()
    try:
        raw, clocks = speech_with_clocks(folder, ready.source)
    except NoSpeech as exc:
        return audibility.inspect_lines(
            samples,
            *identity,
            None,
            event="EMPTY_ASR" if str(exc) == "no timed speech recognized" else "NO_VOICE",
        ), ()
    return audibility.inspect_lines(samples, *identity, raw), clocks


def _transcribe(path: Path, permit: Permit, folder: Path, ready: Prepared) -> Progress | None:
    start = monotonic()
    if request() != (path, permit) or read_work(folder, permit) != ready:
        raise ValueError("authorization has changed")
    print("Checking speech before CPU transcription.", flush=True)
    samples = pcm(folder / AUDIO, ready.source.end_ms)
    quiet = audibility.gate(samples)
    if not quiet:
        speech_model()
    write_state(folder, ready.model_copy(update={"pending": True}))
    if _pause_requested:
        write_state(folder, ready)
        return None
    speech_start = monotonic()
    screen, raw_clocks = _inspect_speech(folder, ready, samples, quiet)
    runtime = round((monotonic() - speech_start) * 1000)
    if request() != (path, permit):
        raise ValueError("authorization has changed")
    if inventory(folder) != ready.hashes:
        raise ValueError("checkpoint content changed")
    proof = screen.model_dump_json().encode()
    if screen.stop:
        save_new(folder, audibility.FILE, proof)
        stopped = ready.model_copy(
            update={"hashes": {**ready.hashes, audibility.FILE: sha256(proof).hexdigest()}}
        )
        write_state(folder, stopped)
        if read_work(folder, permit) != stopped or verified_screen(folder, ready.source) != screen:
            raise ValueError("changed stopped state")
        raise NoSpeech(screen.stop)
    transcript, clocks = screen.selected(raw_clocks)
    if not isinstance(transcript.provenance, Asr):
        raise ValueError("expected ASR provenance")
    print(
        f"Verified intervals={len(screen.lines)} · silent lines withheld={len(screen.lines) - len(clocks)} · quiet or boundary lines retained={sum(d.reason in ('QUIET', 'EDGE') for d in screen.lines)}"
    )
    words = WordIndex.build(transcript, clocks)
    outputs = {
        audibility.FILE: proof,
        "transcript.json": transcript.model_dump_json().encode(),
        "captions.vtt": captions(transcript, 0).encode(),
        "clocks.json": CLOCKS.dump_json(clocks),
        "words.json": words.model_dump_json().encode(),
    }
    outputs["asr-run.json"] = (
        SpeechRun(
            screen_sha256=sha256(proof).hexdigest(),
            runtime_ms=runtime,
            provenance=transcript.provenance,
            proxy_sha256=ready.hashes[VIDEO],
            transcript_sha256=sha256(outputs["transcript.json"]).hexdigest(),
            clocks_sha256=sha256(outputs["clocks.json"]).hexdigest(),
        )
        .model_dump_json()
        .encode()
    )
    for name, data in outputs.items():
        save_new(folder, name, data)
    actual = inventory(folder)
    if set(actual) != ready.hashes.keys() | outputs.keys() or any(
        actual[k] != v for k, v in ready.hashes.items()
    ):
        raise ValueError("checkpoint content changed")
    state = Progress(
        source=ready.source,
        provider=ready.provider,
        moments=(),
        hashes=actual,
        pending=False,
        times=StageTimes(media=ready.media_ms, speech=_elapsed(start))
        if ready.media_ms is not None
        else None,
    )
    write_state(folder, state)
    print(
        f"Seconds · ASR and index {monotonic() - start:.3f} · word pointers={len(words.hits)}",
        flush=True,
    )
    return state


def _finish(
    folder: Path, permit: Permit, state: Progress, transcript: Transcript, *, inspect_only: bool
) -> None:
    """A crash may leave the last checkpoint with the result alone or both final files."""
    start = monotonic()
    result = LocalLesson(
        source=state.source,
        video_sha256=digest(folder / VIDEO),
        provider=state.provider,
        transcript=transcript,
        moments=state.moments,
    )
    canonical = result.model_dump_json().encode()
    written = folder / "result.json"
    if written.exists():
        if checked_bytes(written, 1_000_000) != canonical:
            raise ValueError("local lesson has changed")
    elif inspect_only:
        raise ValueError("missing saved result")
    else:
        if state.times is not None:
            times = state.times.model_copy(update={"assembly": _elapsed(start)})
            state = state.model_copy(update={"times": times})
            write_state(folder, state)
        save_new(folder, written.name, canonical)
    if read_state(folder, permit, completed=True) != state:
        raise ValueError("checkpoint content changed")
    seal = json.dumps(inventory(folder, completed=True)).encode()
    previous = folder / "integrity.json"
    if previous.exists():
        if checked_bytes(previous, 1_000_000) != seal:
            raise ValueError("local lesson has changed")
    elif not inspect_only:
        save_new(folder, previous.name, seal)
    if inspect_only:
        print("Verified saved lesson. Finalization interrupted. No model calls required.")
    else:
        print(
            f"Selected={sum(isinstance(m.alignment, Visual) for m in result.moments)} abstained={sum(m.alignment.kind == 'abstain' for m in result.moments)} unavailable=0"
        )


async def run(path: Path, permit: Permit, folder: Path, *, command: str) -> bool:
    authorize(path, permit)
    provider = Result.model_validate_json(SNAPSHOT.read_bytes()).provider
    verify_provider(provider)
    fresh = not folder.exists()
    finishing = not fresh and (folder / "result.json").exists()
    saved = None if fresh else read_work(folder, permit, completed=finishing)
    if saved and (saved.provider != provider or saved.source.end_ms != inspect_input(path)):
        raise ValueError("provider or media settings changed")
    if (
        command == "status"
        or finishing
        or (isinstance(saved, Prepared) and audibility.FILE in saved.hashes)
    ):
        if saved is None:
            raise ValueError("no checkpoint to resume")
        return await _advance(path, permit, folder, command, saved, provider, finishing, None)
    job = identity(
        dict(
            pipeline="private-resume-v1",
            permission=permit.model_dump(mode="json"),
            provider=provider.model_dump(mode="json"),
        )
    )
    run_id = UUID(folder.name.removeprefix("work-"))
    with processing(Allowance(), job, run_id) as lease:
        if saved is None:
            saved = _start(path, permit, folder, provider)
        complete = await _advance(path, permit, folder, command, saved, provider, False, lease)
        lease.finish("READY" if complete else "PAUSED")
        return complete


async def _advance(
    path: Path,
    permit: Permit,
    folder: Path,
    command: str,
    saved: Prepared | Progress,
    provider: ProviderInfo,
    finishing: bool,
    lease: Lease | None,
) -> bool:
    if isinstance(saved, Prepared):
        if audibility.FILE in saved.hashes:
            reason = verified_screen(folder, saved.source).stop
            if reason is None:
                raise ValueError("unexpected speech receipt")
            raise NoSpeech(reason)
        if command == "status" or _pause_requested:
            print("Verified private media. Speech recognition has not started.")
            duration = "unknown" if saved.media_ms is None else f"{saved.media_ms} ms"
            print(f"Original media {duration} · 0 cloud requests · no model calls.")
            return False
        if lease is None:
            raise BudgetError("MISSING_RUN")
        state = _transcribe(path, permit, folder, saved)
        if state is None:
            return False
    else:
        state = saved
    started = monotonic()
    transcript = _validate_speech(folder, state.source, indexed=True)
    verified = _verify_calls(folder, provider, transcript, state.moments)
    validation_ms = _elapsed(started)
    started = monotonic()
    steps = detect(transcript)
    detection_ms = _elapsed(started)
    print(
        f"Timed lines={len(transcript.utterances)} cues={len(steps)} truncated={truncated(transcript)} saved={len(state.moments)}",
        flush=True,
    )
    if command in ("prepare", "status") or _pause_requested:
        if finishing:
            _finish(folder, permit, state, transcript, inspect_only=True)
        _show_usage(state.times, verified, state.moments)
        return False
    start = monotonic()
    source = state.source
    progress = len(state.moments)
    if finishing and progress != len(steps):
        raise ValueError("incomplete local job")
    times = state.times
    if times is not None and not finishing:
        times = times.model_copy(
            update={
                "detection": times.detection + detection_ms,
                "validation": times.validation + validation_ms,
            }
        )
    started = monotonic()
    grid = (
        decoded_times(folder / VIDEO, source.end_ms) if progress < len(steps) else frozenset[int]()
    )
    grid_ms = _elapsed(started) if grid else 0
    worker: StrandsLocal | None = None
    for i, step in enumerate(steps[progress:], progress + 1):
        if _pause_requested:
            return False
        line = transcript.utterances[step.utterance_index]
        started = monotonic()
        candidates = frames(folder, source, line, grid)
        if times is not None:
            times = times.model_copy(update={"frames": times.frames + grid_ms + _elapsed(started)})
            grid_ms = 0
        planned = {frame_path(folder, s.at_ms).name: s.sha256 for s in candidates}
        expected = planned | state.hashes
        if inventory(folder) != expected:
            raise ValueError("checkpoint content changed")
        state = state.model_copy(update={"hashes": expected, "times": times})
        write_state(folder, state)
        if request() != (path, permit):
            raise ValueError("authorization has changed")
        if _pause_requested:
            return False
        if lease is None:
            raise BudgetError("MISSING_RUN")
        if worker is None:
            worker = StrandsLocal()
        if worker.info != provider:
            raise ValueError("local model differs from reviewed provider")
        if request() != (path, permit):
            raise ValueError("authorization has changed")
        write_state(folder, state.model_copy(update={"pending": True}))
        if _pause_requested:
            write_state(folder, state)
            return False
        before = len(worker.turns)
        guarded = Guarded(worker, lease, i, lambda: request() == (path, permit))
        started = monotonic()
        answer, key, attempts = await select(guarded, folder, line, candidates)
        alignment_ms = _elapsed(started)
        started = monotonic()
        turns = worker.turns[before:]
        save_new(folder, f"turns-{i}.json", json.dumps([t.model_dump() for t in turns]).encode())
        if not 1 <= attempts <= 2 or len(turns) != attempts:
            raise ValueError("missing invocation evidence")
        if isinstance(answer, Unavailable):
            raise ValueError("incomplete inference")
        raw = load(folder / f"vision-{key}.json")
        if raw is None:
            raise ValueError("missing model record")
        check_turn(turns[-1], line, candidates, raw)
        moment = Moment(
            cue=step.cue,
            utterance_index=step.utterance_index,
            amounts=step.amounts,
            candidates=candidates,
            alignment=answer,
        )
        actual = inventory(folder)
        if set(actual) != state.hashes.keys() | {f"turns-{i}.json", f"vision-{key}.json"} or any(
            actual.get(k) != v for k, v in state.hashes.items()
        ):
            raise ValueError("checkpoint content changed")
        if times is not None:
            times = times.model_copy(
                update={
                    "alignment": times.alignment + alignment_ms,
                    "validation": times.validation + _elapsed(started),
                }
            )
        state = Progress(
            times=times,
            source=source,
            provider=provider,
            moments=(*state.moments, moment),
            hashes=actual,
            pending=False,
        )
        write_state(folder, state)
        print(f"Cue {i}/{len(steps)} · Strands invocations={attempts} · {answer.kind}", flush=True)
        if _pause_requested or (command == "step" and i < len(steps)):
            return False
    if request() != (path, permit) or read_state(folder, permit, completed=finishing) != state:
        raise ValueError("authorization has changed")
    started = monotonic()
    _verify_calls(folder, provider, transcript, state.moments)
    if times is not None and not finishing:
        times = times.model_copy(update={"validation": times.validation + _elapsed(started)})
        state = state.model_copy(update={"times": times})
    _finish(folder, permit, state, transcript, inspect_only=False)
    print(f"Seconds · verification, alignment and assembly this session {monotonic() - start:.3f}")
    return True


def existing() -> Path:
    _, permit = request()
    return verified_job(permit)


def verified_job(permit: Permit) -> Path:
    """Recheck a completed private run against a separately provided authorization."""
    from andaaz.local import check_partition

    check_partition(permit.sha256)
    return _verify_folder(permit, JOBS / permit.sha256)


def _verify_folder(permit: Permit, folder: Path) -> Path:
    actual = inventory(folder, completed=True)
    expected = json.loads(checked_file(folder / "integrity.json"))
    if actual != expected:
        raise ValueError("local lesson has changed")
    if Permit.model_validate_json(checked_file(folder / "permission.json", 16384)) != permit:
        raise ValueError("authorization has changed")
    result = LocalLesson.model_validate_json(checked_file(folder / "result.json"))
    indexed = any(n in actual for n in (STATE, "words.json", "clocks.json"))
    times = None
    if indexed:
        state = read_state(folder, permit, completed=True)
        times = state.times
        if (result.source, result.provider, result.moments) != (
            state.source,
            state.provider,
            state.moments,
        ):
            raise ValueError("state and result disagree")
    if (
        result.source.sha256 != permit.sha256
        or result.video_sha256 != digest(folder / VIDEO)
        or result.source.dish != permit.dish
        or result.source.credit != permit.credit
        or result.provider != Result.model_validate_json(SNAPSHOT.read_bytes()).provider
        or result.transcript != _validate_speech(folder, result.source, indexed=indexed)
    ):
        raise ValueError("incorrect recording")
    calls = _verify_calls(folder, result.provider, result.transcript, result.moments)
    milliseconds = sum(t.elapsed_ms for t in calls)
    if times is not None:
        speech_run = SpeechRun.model_validate_json(checked_file(folder / "asr-run.json", 16384))
        if times.assembly is None or times.speech < speech_run.runtime_ms:
            raise ValueError("invalid stage receipt")
    print(
        f"Recorded · {result.provider.route} · {result.provider.model} · {len(result.transcript.utterances)} lines · {len(result.moments)} cues · {len(calls)} invocations · {milliseconds} ms in SDK"
    )
    _show_usage(times, calls, result.moments)
    return folder


def _show_usage(times: StageTimes | None, calls: list[Turn], moments: tuple[Moment, ...]) -> None:
    if times is None:
        print("Original stages unavailable for this earlier job.")
    elif times.assembly is None:
        print(
            f"Saved stages · media {times.media} ms · speech {times.speech} ms · {len(calls)} saved calls · assembly pending"
        )
    else:
        print(
            "Original stages · "
            + " · ".join(f"{name} {ms} ms" for name, ms in times.model_dump().items())
        )
    print(
        f"{tokens([c.input_tokens for c in calls])} input tokens · {tokens([c.output_tokens for c in calls])} output tokens · {sum(m.alignment.kind == 'abstain' for m in moments)} declined · 0 invalid saved cues · Local only, 0 cloud requests, USD 0 cloud cost."
    )


def tokens(values: list[int | None]) -> str:
    return "unknown" if None in values else str(sum(n for n in values if n is not None))


def pending(permit: Permit) -> Path | None:
    match = None
    for previous in JOBS.glob("work-*"):
        if previous.is_symlink() or not previous.is_dir():
            raise ValueError("unexpected job link")
        old = previous / "permission.json"
        if not old.exists():
            raise ValueError("unfinished job needs review")
        if Permit.model_validate_json(checked_file(old, 16384)).sha256 != permit.sha256:
            continue
        if (previous / STATE).is_file():
            if match is not None:
                raise ValueError("unfinished job needs review")
            match = previous
        else:
            raise ValueError("unfinished job needs review")
    return match


def process(path: Path, permit: Permit, command: str = "process") -> None:
    JOBS.mkdir(mode=0o700, exist_ok=True)
    with lock_job(JOBS):
        if request() != (path, permit):
            raise ValueError("authorization has changed")
        folder = JOBS / permit.sha256
        if folder.is_symlink():
            raise ValueError("unexpected job link")
        if folder.exists():
            existing()
            print("Already processed. Verified saved output. Zero new model calls.")
            return
        stage = pending(permit)
        if stage is None:
            if command == "status":
                print("No saved transcript for this recording.")
                return
            if command == "resume":
                raise ValueError("no checkpoint to resume")
            stage = JOBS / ("work-" + str(uuid4()))
        elif command == "process":
            paused = read_work(stage, permit, completed=(stage / "result.json").exists())
            if isinstance(paused, Prepared) and audibility.FILE in paused.hashes:
                raise NoSpeech(verified_screen(stage, paused.source).stop)
            raise ValueError("paused job exists, use make local-resume")
        print("Checkpoint", stage.name, flush=True)
        if not asyncio.run(run(path, permit, stage, command=command)):
            print("Paused. Verified saved progress. Run make local-resume to continue.")
            return
        _verify_folder(permit, stage)
        if request() != (path, permit):
            raise ValueError("authorization has changed")
        if folder.exists() or folder.is_symlink():
            raise ValueError("competing final result")
        stage.rename(folder)
        with private_directory(JOBS) as parent:
            os.fsync(parent)
        print("Ready. Run make local-viewer.")


def viewer(
    folder: Path, mode: Literal["--original", "--reviewed", "--check"], data: bytes = b""
) -> None:
    if len(data) > 16384 or bool(data) != (mode == "--reviewed"):
        raise ValueError("missing or oversized review")
    # The parent owns the staging area, including after timeout or a killed writer.
    with (
        private_directory(JOBS.parent),
        TemporaryDirectory(dir=JOBS.parent, prefix=".viewer-") as stage,
    ):
        start = monotonic()
        report, _ = bounded(
            ["node", "scripts/private.mjs", str(folder), mode, os.path.relpath(stage)],
            timeout=120 if mode == "--check" else 90,
            output_limit=64_000,
            input_data=data,
        )
        print(f"Viewer build and checks this session · {_elapsed(start)} ms")
        sys.stdout.write(report.decode())


def reviewed_viewer() -> None:
    folder = existing()
    result = LocalLesson.model_validate_json(checked_file(folder / "result.json"))
    review = Journal(result, Path("data/jobs/reviews")).snapshot()
    if review.result_sha256 != digest(folder / "result.json"):
        raise ValueError("noncanonical private result")
    viewer(folder, "--reviewed", review.model_dump_json().encode())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=[
            "check",
            "process",
            "viewer",
            "reviewed",
            "smoke",
            "status",
            "prepare",
            "step",
            "resume",
        ],
    )
    args = parser.parse_args()
    os.umask(0o077)
    try:
        path, permit = request()
        if args.command == "check":
            print(f"Authorized for local processing · {inspect_input(path)} ms")
        elif args.command == "viewer":
            viewer(existing(), "--original")
        elif args.command == "reviewed":
            reviewed_viewer()
        elif args.command == "smoke":
            viewer(existing(), "--check")
        else:
            signal.signal(signal.SIGINT, _pause)
            signal.signal(signal.SIGTERM, _pause)
            process(path, permit, args.command)
    except BudgetError as error:
        print(str(error), "Inspect make local-budget. See docs/private.md.", file=sys.stderr)
        return 4
    except InvalidMedia:
        print(
            "INPUT_INVALID Check duration, tracks, start times and media integrity. See docs/private.md.",
            file=sys.stderr,
        )
        return 2
    except NoSpeech as error:
        print(
            "NO_SPEECH",
            str(error),
            "Use make manual-status for attributed human input or notes. See docs/editions.md.",
            file=sys.stderr,
        )
        return 2
    except (ValueError, OSError, subprocess.SubprocessError, RuntimeError) as error:
        if isinstance(error, ValidationError):
            detail = "Input or evidence contract invalid"
        elif isinstance(error, ValueError) and str(error) == "no owner decisions":
            print(
                "No owner decisions. Use make local-viewer for the original lesson.",
                file=sys.stderr,
            )
            return 2
        elif isinstance(error, ValueError):
            fixed = {
                "unfinished job needs review",
                "paused job exists, use make local-resume",
                "no checkpoint to resume",
                "checkpoint content changed",
                "stream starts are misaligned",
                "held-out source is locked",
                "expected permission.json",
                "input identity mismatch",
                "expected 30 to 180 seconds",
                "no audible signal",
                "no speech detected",
                "no timed speech recognized",
                "expected regular input up to 100 MB",
                "incomplete inference",
                "local lesson has changed",
                "authorization has changed",
                "could not inspect the recording",
            }
            detail = str(error) if str(error) in fixed else "Input or evidence check failed"
        else:
            detail = type(error).__name__
        hint = (
            ". Use a clip with clear spoken instructions. No lesson was created."
            if detail in {"no audible signal", "no speech detected", "no timed speech recognized"}
            else ". Check authorization, recording, weights and loopback provider."
        )
        if detail == "expected regular input up to 100 MB":
            detail = "INPUT_SIZE " + detail
        elif detail == "input identity mismatch":
            detail = "INPUT_INVALID " + detail
        print(detail + hint + " See docs/private.md.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    from andaaz.privacy import owner_command

    raise SystemExit(owner_command(main))
