"""Conservative PCM checks. Low volume is a review signal, never proof of silence."""

from typing import Literal

import numpy as np
from numpy.typing import NDArray
from pydantic import Field

from andaaz.contracts import Asr, Digest, Millis, Record, Transcript
from andaaz.locate import Word
from andaaz.voice import MAX_SAMPLES

type Signal = NDArray[np.float32]
type Clocks = tuple[tuple[Word, ...], ...]
type Stop = Literal["BELOW_GATE", "NO_VOICE", "EMPTY_ASR", "ALL_SILENT"]
type Reason = Literal["KEEP", "DIGITAL_SILENCE", "QUIET", "EDGE"]

FILE = "speech-screen.json"
FRAME = 320  # 20 ms at 16 kHz
PAD = 120 * 16
SCALE = 32768


class Levels(Record):
    samples: int = Field(gt=0, le=MAX_SAMPLES)
    quiet_samples: int = Field(ge=0, le=MAX_SAMPLES)

    @property
    def below_gate(self) -> bool:
        return self.quiet_samples * 10 >= self.samples * 9


def levels(x: Signal) -> Levels:
    """Count samples in frames at or below -50 dBFS. Weight a partial tail by its length."""
    if (
        x.dtype != np.float32
        or x.ndim != 1
        or not 0 < len(x) <= MAX_SAMPLES
        or not np.isfinite(x).all()
        or np.max(np.abs(x)) > 1
    ):
        raise ValueError("invalid normalized signal")
    starts = np.arange(0, len(x), FRAME)
    widths = np.minimum(FRAME, len(x) - starts)
    energy = np.add.reduceat(x.astype(np.float64) ** 2, starts)
    return Levels(samples=len(x), quiet_samples=int(widths[energy * 100_000 <= widths].sum()))


def gate(x: Signal) -> bool:
    return levels(x).below_gate


class Interval(Record):
    start_ms: Millis
    end_ms: Millis
    peak: int = Field(ge=0, le=SCALE)
    guard_peak: int = Field(ge=0, le=SCALE)
    reason: Reason


def interval(x: Signal, start_ms: int, end_ms: int) -> Interval:
    left, right = start_ms * 16, end_ms * 16
    if not 0 <= left < right <= len(x):
        raise ValueError("missing audio evidence")
    core = x[left:right]
    guard = x[max(0, left - PAD) : right + PAD]
    peak = int(np.ceil(float(np.max(np.abs(core))) * SCALE))
    extended = int(np.ceil(float(np.max(np.abs(guard))) * SCALE))
    reason: Reason
    if extended == 0:
        reason = "DIGITAL_SILENCE"
    elif peak == 0:
        reason = "EDGE"
    elif gate(core):
        reason = "QUIET"
    else:
        reason = "KEEP"
    return Interval(start_ms=start_ms, end_ms=end_ms, peak=peak, guard_peak=extended, reason=reason)


class Screen(Record):
    version: Literal["pcm-20ms-guard120-v1"] = "pcm-20ms-guard120-v1"
    source: Digest
    proxy: Digest
    audio: Digest
    duration_ms: int = Field(ge=30_000, le=180_000)
    volume: Levels
    original: Transcript | None
    lines: tuple[Interval, ...] = Field(max_length=200)
    stop: Stop | None

    def verify(self, x: Signal, source: str, proxy: str, audio: str, duration_ms: int) -> None:
        expected = inspect_lines(
            x,
            source,
            proxy,
            audio,
            duration_ms,
            self.original,
            event=self.stop if self.stop in ("NO_VOICE", "EMPTY_ASR") else None,
        )
        if self != expected:
            raise ValueError("incorrect acoustic record")

    def retained(self) -> Transcript:
        if self.stop or self.original is None:
            raise ValueError("no usable automatic speech")
        lines = tuple(
            s
            for s, decision in zip(self.original.utterances, self.lines, strict=True)
            if decision.reason != "DIGITAL_SILENCE"
        )
        return Transcript(
            source_sha256=self.source, provenance=self.original.provenance, utterances=lines
        )

    def selected(self, clocks: Clocks) -> tuple[Transcript, Clocks]:
        transcript = self.retained()
        return transcript, tuple(
            words
            for words, decision in zip(clocks, self.lines, strict=True)
            if decision.reason != "DIGITAL_SILENCE"
        )


def inspect_lines(
    x: Signal,
    source: str,
    proxy: str,
    audio: str,
    duration_ms: int,
    raw: Transcript | None,
    *,
    event: Literal["NO_VOICE", "EMPTY_ASR"] | None = None,
) -> Screen:
    """Recompute decisions without a recognizer. Runtime no-voice and empty events are recorded."""
    volume = levels(x)
    if abs(duration_ms * 16 - len(x)) > 800:
        raise ValueError("different audio clock")
    lines: tuple[Interval, ...] = ()
    stop: Stop | None = None
    if volume.below_gate:
        if raw is not None or event:
            raise ValueError("unexpected recognition for quiet clip")
        stop = "BELOW_GATE"
    elif raw is None:
        if not event:
            raise ValueError("missing speech outcome")
        stop = event
    else:
        if (
            event
            or not isinstance(raw.provenance, Asr)
            or raw.provenance.audio_sha256 != audio
            or raw.source_sha256 != source
            or raw.utterances[-1].end_ms > duration_ms
        ):
            raise ValueError("wrong speech binding")
        lines = tuple(interval(x, line.start_ms, line.end_ms) for line in raw.utterances)
        if all(d.reason == "DIGITAL_SILENCE" for d in lines):
            stop = "ALL_SILENT"
    return Screen(
        source=source,
        proxy=proxy,
        audio=audio,
        duration_ms=duration_ms,
        volume=volume,
        original=raw,
        lines=lines,
        stop=stop,
    )
