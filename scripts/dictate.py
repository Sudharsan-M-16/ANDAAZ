"""Run one explicitly requested speech draft against local authorized intake."""

import argparse
import os
import subprocess
import sys
from collections.abc import Iterable
from importlib import import_module
from importlib.metadata import version
from itertools import islice
from pathlib import Path
from time import perf_counter_ns
from typing import Any

from scripts import indic, ingest
from scripts.editions import MANUAL, Media, prepare, recorded
from scripts.library import HOME
from scripts.product.language_assets import (
    LARGE_FILES,
    LARGE_FOLDER,
    MODEL,
    SPECS,
    verify,
)

from andaaz import audibility, voice
from andaaz.cache import fingerprint
from andaaz.dictation import (
    REVISIONS,
    Choice,
    Drafts,
    Failure,
    Request,
    Response,
    Segment,
)
from andaaz.inputs import digest
from andaaz.local import NoSpeech
from andaaz.locate import Word
from andaaz.media import AUDIO
from andaaz.speech import pcm

DRAFTS = HOME / "dictation"
# Resolve only the reviewed package assets. Never use a user-supplied model path.
REPO = Path(__file__).resolve().parents[1]
SETTINGS = dict(
    beam_size=5,
    temperature=0.0,
    word_timestamps=True,
    condition_on_previous_text=False,
    vad_filter=True,
)


def plan(meta: Media, choice: Choice) -> Drafts:
    if not meta.audible or not meta.audio:
        raise NoSpeech("no audible signal")
    large = choice.variant == "large-v3"
    config = (
        indic.configuration(choice.hint)
        if choice.variant == "indic"
        else fingerprint(
            "dictation-1",
            SETTINGS,
            voice.VAD_SHA256,
            voice.OPTIONS,
            {k: v for k, v in (LARGE_FILES if large else SPECS).items() if "/" not in k},
            "cpu-int8-6",
            *[version(p) for p in ("faster-whisper", "ctranslate2", "onnxruntime", "numpy")],
        )
    )
    request = Request(
        source=meta.permit.sha256,
        permission=fingerprint(meta.permit.model_dump()),
        length_ms=meta.end_ms,
        proxy=meta.video,
        audio=meta.audio,
        variant=choice.variant,
        revision=REVISIONS[choice.variant],
        config=config,
        hint=choice.hint,
    )
    return Drafts(DRAFTS, request, audio=MANUAL / request.source / AUDIO)


def weights(request: Request) -> Path:
    large = request.variant == "large-v3"
    folder = REPO / (LARGE_FOLDER if large else MODEL)
    expected = {k: v for k, v in (LARGE_FILES if large else SPECS).items() if "/" not in k}
    for name, (size, want) in expected.items():
        verify(folder / name, size, want)
    if {f.name for f in folder.iterdir()} != set(expected) or request.revision != REVISIONS[
        request.variant
    ]:
        raise ValueError("unregistered model")
    return folder


def convert(segments: Iterable[Any]) -> tuple[Segment, ...]:
    return tuple(
        Segment(
            start=s.start,
            end=s.end,
            text=s.text,
            logprob=s.avg_logprob,
            no_speech=s.no_speech_prob,
            words=tuple(
                Word(text=w.word, start_ms=round(w.start * 1000), end_ms=round(w.end * 1000))
                for w in islice(s.words or (), 501)
            ),
        )
        for s in islice(segments, 201)
    )


def decode(q: Request) -> Response | Failure:
    start = perf_counter_ns()
    audio = MANUAL / q.source / AUDIO
    signal = pcm(audio, q.length_ms)
    if digest(audio) != q.audio:
        raise ValueError("audio changed")
    if audibility.gate(signal):
        return Failure(error="NO_VOICE")
    spans = tuple((a // 16, (b + 15) // 16) for a, b in voice.activity(signal))
    if not spans:
        return Failure(error="NO_VOICE")
    if q.variant == "indic":
        result = indic.decode(q, signal, spans, start)
    else:
        result = whisper(q, signal, spans, start)
    if isinstance(result, Failure):
        return result
    return result.model_copy(update={"support": result.decisions(signal)})


def whisper(
    q: Request, signal: audibility.Signal, spans: voice.Intervals, start: int
) -> Response | Failure:
    model = import_module("faster_whisper").WhisperModel(
        str(weights(q)), device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True
    )
    print(f"Decoding {q.variant}, {q.hint}, {len(spans)} voice intervals.", flush=True)
    segments, info = model.transcribe(
        signal,
        language=None if q.hint == "auto" else q.hint,
        vad_parameters=dict(voice.OPTIONS),
        **SETTINGS,
    )
    if info.language not in ("en", "ta", "hi") or (q.hint != "auto" and info.language != q.hint):
        return Failure(error="LANGUAGE")
    result = convert(segments)
    if not result:
        return Failure(error="NO_WORDS")
    return Response(
        language=info.language,
        segments=result,
        speech=spans,
        elapsed_ms=(perf_counter_ns() - start) // 1_000_000,
    )


def execute(choice: Choice, retry: bool = False) -> None:
    path, permit = ingest.request()
    meta = prepare(path, permit)
    drafts = plan(meta, choice)

    def invoke() -> Response | Failure:
        if ingest.request() != (path, permit) or recorded(permit) != meta:
            raise ValueError("expired authorization")
        return decode(drafts.request)

    row, fresh = drafts.run(invoke, retry=retry)
    if ingest.request() != (path, permit) or recorded(permit) != meta or drafts.saved() != row:
        raise ValueError("changed inputs")
    print(
        f"{'Fresh' if fresh else 'Cached'} slot {row.slot}, request {row.request.key}, receipt {row.checksum}."
    )
    if isinstance(row.result, Failure):
        print("Speech draft failed", row.result.error)
        if row.result.error in {"NO_VOICE", "NO_WORDS"}:
            raise NoSpeech(row.result.error)
        raise ValueError("no approved speech")
    chapter = row.chapter(permit)
    if row.result.support is not None:
        print("Silent intervals withheld", len(row.result.segments) - len(chapter.quotes))
    print(
        f"{row.result.language} · {len(chapter.quotes)} lines · "
        f"{sum(len(q.words) for q in chapter.quotes)} bound word clocks · "
        f"{sum(len(s.words) for s in row.result.segments)} recognized word records · "
        f"{len(chapter.navigation.items)} mentions · {row.result.elapsed_ms} ms original decode and setup."
    )
    print("Review the audio before relying on this draft. No visual inference.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=tuple(REVISIONS))
    parser.add_argument("hint", choices=("auto", "en", "ta", "hi"))
    parser.add_argument(
        "--retry", action="store_true", help="one explicit retry of a failed or interrupted draft"
    )
    args = parser.parse_args()
    os.umask(0o077)
    try:
        execute(Choice(variant=args.variant, hint=args.hint), args.retry)
    except NoSpeech:
        print("NO_SPEECH · Check the recording or use attributed manual entry.", file=sys.stderr)
        return 2
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, KeyError):
        print(
            "No usable draft. Check permit, media, model files, prior attempts or supply timed human speech.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    from andaaz.privacy import owner_command

    raise SystemExit(owner_command(main))
