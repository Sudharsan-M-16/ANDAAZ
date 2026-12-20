"""Capture word times at the existing recognizer boundary and profile RC1 without vision."""

import os
import resource
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from typing import cast

from pydantic import Field, TypeAdapter

from andaaz.cache import fingerprint, load, store
from andaaz.contracts import Asr, Digest, Millis, Record, Transcript, Utterance
from andaaz.evidence import detect, truncated
from andaaz.inputs import ASR_REVISION, digest
from andaaz.media import AUDIO
from andaaz.speech import Segment, lines, pcm, recognize

from .media import BASE, DEV, DOCS, fixed, references


class Word(Record):
    text: str = Field(min_length=1, max_length=500)
    start_ms: Millis
    end_ms: Millis


class TimedSegment(Record):
    start: float
    end: float
    text: str = Field(min_length=1, max_length=500)
    words: tuple[Word, ...] = Field(max_length=500)


@dataclass(frozen=True)
class Clock:
    start_ms: int
    end_ms: int


def catalog_lines(segments: tuple[TimedSegment, ...], length: int) -> tuple[Utterance, ...]:
    # RC1's pure joiner only reads the two clock fields from its Source.
    # Do not give research recordings a fabricated public catalog license.
    join = cast(Callable[[Iterable[Segment], Clock], tuple[Utterance, ...]], lines)
    return join(segments, Clock(0, length))


class Decode(Record):
    provenance: Asr
    source_sha256: Digest
    length_ms: Millis
    segments: tuple[TimedSegment, ...] = Field(min_length=1, max_length=200)
    elapsed_ms: int = Field(ge=0)
    cpu_ms: int = Field(ge=0)
    peak_rss_kib: int = Field(gt=0)

    def baseline(self) -> Transcript:
        return Transcript(
            source_sha256=self.source_sha256,
            provenance=self.provenance,
            utterances=catalog_lines(self.segments, self.length_ms),
        )


def provenance(audio_sha256: str, length: int) -> Asr:
    return Asr(
        kind="asr",
        engine="faster-whisper",
        version=version("faster-whisper"),
        model="Systran/faster-whisper-small.en",
        revision=ASR_REVISION,
        audio_sha256=audio_sha256,
        config_sha256=fingerprint(
            "en-small-int8-cpu6-beam5-temp0-words-context-join-v1",
            version("ctranslate2"),
            0,
            length,
        ),
    )


def decode(audio: Path, source_sha256: str, asr: Asr, length: int) -> Decode:
    start, cpu = perf_counter_ns(), process_time_ns()
    raw = recognize(pcm(audio, length))
    segments: list[TimedSegment] = []
    for segment in raw:
        words = tuple(
            Word(text=w.word, start_ms=round(w.start * 1000), end_ms=round(w.end * 1000))
            for w in (getattr(segment, "words", None) or ())
        )
        segments.append(
            TimedSegment(start=segment.start, end=segment.end, text=segment.text, words=words)
        )
    return Decode(
        provenance=asr,
        source_sha256=source_sha256,
        length_ms=length,
        segments=tuple(segments),
        elapsed_ms=(perf_counter_ns() - start) // 1_000_000,
        cpu_ms=(process_time_ns() - cpu) // 1_000_000,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


def recording(name: str, *, allow_asr: bool = False) -> Decode:
    spec = fixed(name)
    identity = spec.identity
    length = identity.end - identity.start
    folder = BASE / name
    audio = folder / AUDIO
    if audio.is_symlink() or digest(audio) != spec.audio:
        raise ValueError("wrong development audio")
    asr = provenance(spec.audio, length)
    cache = folder / "word-timings.json"
    content = load(cache)
    if content is None:
        if not allow_asr:
            raise ValueError("missing decode, run the explicit development profile")
        result = decode(audio, identity.source, asr, length)
        store(cache, result.model_dump_json())
    else:
        result = Decode.model_validate_json(content)
    if (
        result.provenance != asr
        or result.source_sha256 != identity.source
        or result.length_ms != length
    ):
        raise ValueError("stale ASR capture")
    locked = TypeAdapter(dict[str, dict[str, str]]).validate_json(
        (DOCS / "rc1-lock.json").read_bytes()
    )[name]
    if (
        fingerprint(result.model_dump(exclude={"elapsed_ms", "cpu_ms", "peak_rss_kib"}))
        != locked["asr_identity"]
    ):
        raise ValueError("ASR output differs from the profiled development input")
    return result


def profile() -> None:
    for name in DEV:
        sheet = references(name)
        words_path = BASE / name / "word-timings.json"
        cached = words_path.exists()
        output = recording(name, allow_asr=True)
        transcript = output.baseline()
        total = sum(len(s.words) for s in output.segments)
        long = sum(u.end_ms - u.start_ms > 12000 for u in transcript.utterances)
        print(
            f"{name} · {len(sheet.rows)} references · {'cached' if cached else 'fresh'} · {total} words · {len(output.segments)} segments · {len(transcript.utterances)} lines · {long} >12s · {len(detect(transcript))} retained · {truncated(transcript)} truncated"
        )
        print(
            f"ASR {output.elapsed_ms} ms · CPU {output.cpu_ms} ms · peak {output.peak_rss_kib} KiB · {digest(words_path)}",
            flush=True,
        )


if __name__ == "__main__":
    os.umask(0o077)
    profile()
