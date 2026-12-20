"""Whole-recording voice activity checks. Never cut or re-time audio samples."""

from importlib import import_module
from importlib.metadata import distribution, version
from pathlib import Path
from typing import Annotated

import numpy as np
from numpy.typing import NDArray
from pydantic import Field, TypeAdapter

from andaaz.contracts import Record
from andaaz.inputs import digest

VAD_SHA256 = "4cbf549b8326f60f80f2536d9eefeb450a9abe83365a098031c89719f1be17d2"
OPTIONS = {
    "threshold": 0.5,
    "min_speech_duration_ms": 250,
    "min_silence_duration_ms": 500,
    "speech_pad_ms": 0,
}
RATE = 16_000
MAX_SAMPLES = 180 * RATE + 800
Intervals = tuple[tuple[int, int], ...]


class Window(Record):
    start: int
    end: int


WINDOWS = TypeAdapter(Annotated[list[Window], Field(max_length=MAX_SAMPLES // 4000)])


def intervals(raw: object, count: int) -> Intervals:
    last = 0
    result: list[tuple[int, int]] = []
    for w in WINDOWS.validate_python(raw):
        if w.start < last or w.end > count or w.end - w.start < 4000:
            raise ValueError("invalid voice span")
        result.append((w.start, w.end))
        last = w.end
    return tuple(result)


def weights() -> Path:
    if version("faster-whisper") != "1.2.1":
        raise ValueError("unverified voice model version")
    return Path(
        str(distribution("faster-whisper").locate_file("faster_whisper/assets/silero_vad_v6.onnx"))
    )


def activity(samples: NDArray[np.float32]) -> Intervals:
    if samples.ndim != 1 or not 0 < samples.size <= MAX_SAMPLES or not np.isfinite(samples).all():
        raise ValueError("invalid voice samples")
    path = weights()
    if (
        path.is_symlink()
        or not path.is_file()
        or path.stat().st_size > 2_000_000
        or digest(path) != VAD_SHA256
    ):
        raise ValueError("voice model weight mismatch")
    module = import_module("faster_whisper.vad")
    if Path(module.get_assets_path()) / "silero_vad_v6.onnx" != path:
        raise ValueError("voice model path mismatch")
    raw = module.get_speech_timestamps(samples, sampling_rate=RATE, **OPTIONS)
    return intervals(raw, len(samples))
