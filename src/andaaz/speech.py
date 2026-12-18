"""CPU-only timed transcription, with a pinned local model and explicit PCM decoding."""

import wave
from collections.abc import Iterable
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from andaaz.cache import fingerprint, load, store
from andaaz.contracts import Asr, Source, Transcript, Utterance
from andaaz.inputs import ASR_REVISION, digest, speech_model
from andaaz.media import AUDIO


class Segment(Protocol):
    start: float
    end: float
    text: str


def pcm(path: Path, duration_ms: int) -> NDArray[np.float32]:
    # Supplying the decoded wave avoids a second decoder and PyAV version-specific file APIs.
    with wave.open(str(path), "rb") as audio:
        if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, 16_000):
            raise ValueError("expected mono 16-bit 16 kHz PCM")
        if abs(audio.getnframes() - duration_ms * 16) > 800:
            raise ValueError("incorrect audio duration")
        raw = audio.readframes(audio.getnframes())
        if len(raw) != audio.getnframes() * 2:
            raise ValueError("truncated PCM")
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / np.float32(32768)


def recognize(samples: NDArray[np.float32]) -> Iterable[Segment]:
    # Whisper is loaded only on a cache miss. Its wheel ships no type stubs.
    model = import_module("faster_whisper").WhisperModel(
        str(speech_model()),
        device="cpu",
        compute_type="int8",
        cpu_threads=6,
        local_files_only=True,
    )
    segments, _ = model.transcribe(
        samples,
        language="en",
        word_timestamps=True,
        beam_size=5,
        temperature=0.0,
        condition_on_previous_text=True,
    )
    return segments


def lines(segments: Iterable[Segment], source: Source) -> tuple[Utterance, ...]:
    result: list[Utterance] = []
    for segment in segments:
        start = source.start_ms + round(segment.start * 1000)
        end = source.start_ms + round(segment.end * 1000)
        if not source.start_ms <= start < end <= source.end_ms:
            raise ValueError("ASR segment outside clip")
        text = segment.text.strip()
        # Rejoin adjacent sentence fragments. Never rewrite the recognized words.
        if (
            result
            and not result[-1].text.endswith((".", "?", "!"))
            and 0 <= start - result[-1].end_ms < 1000
            and end - result[-1].start_ms <= 12000
        ):
            previous = result.pop()
            start = previous.start_ms
            text = previous.text + " " + text
        result.append(Utterance(start_ms=start, end_ms=end, text=text))
    return tuple(result)


def transcribe(folder: Path, source: Source) -> Transcript:
    audio = folder / AUDIO
    config = fingerprint(
        "en-small-int8-cpu6-beam5-temp0-words-context-join-v1",
        version("ctranslate2"),
        source.start_ms,
        source.end_ms,
    )
    asr = Asr(
        kind="asr",
        engine="faster-whisper",
        version=version("faster-whisper"),
        model="Systran/faster-whisper-small.en",
        revision=ASR_REVISION,
        audio_sha256=digest(audio),
        config_sha256=config,
    )
    key = fingerprint(source.sha256, asr.model_dump())
    cache = folder / f"asr-{key}.json"
    raw = load(cache)
    if raw is not None:
        saved = Transcript.model_validate_json(raw)
        if saved.provenance != asr or saved.source_sha256 != source.sha256:
            raise ValueError("transcript cache mismatch")
        return saved
    segments = recognize(pcm(audio, source.length_ms))
    transcript = Transcript(
        source_sha256=source.sha256, provenance=asr, utterances=lines(segments, source)
    )
    store(cache, transcript.model_dump_json())
    return transcript
