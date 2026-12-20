"""Opt-in IndicConformer draft. Only the reviewed on-disk export can execute."""

from collections.abc import Callable
from importlib.metadata import version
from time import perf_counter_ns

import numpy as np
from pydantic import TypeAdapter
from scripts.product import ctc_assets as assets
from scripts.product import ctc_decode as decoder
from scripts.product.ctc_worker import BLANK, Float
from scripts.product.language_assets import verify

from andaaz import voice
from andaaz.cache import fingerprint
from andaaz.dictation import (
    WINDOW_MS,
    Failure,
    IndicSegment,
    Request,
    Response,
    voice_windows,
)

PINS = {"onnxruntime": "1.32.0", "numpy": "2.5.5", "faster-whisper": "1.2.1"}


def configuration(lang: str) -> str:
    return fingerprint(
        "indic-greedy-v1",
        assets.REPO,
        assets.REV,
        assets.MODELS[lang],
        assets.VOCAB,
        voice.VAD_SHA256,
        voice.OPTIONS,
        WINDOW_MS,
        "cpu-float32-6",
        PINS,
    )


def vocabulary(lang: str) -> list[str]:
    if any(version(k) != expected for k, expected in PINS.items()):
        raise ValueError("changed speech runtime")
    model = f"{lang}/model.onnx"
    verify(assets.ROOT / model, *assets.FILES[model])
    path = assets.ROOT / "tokens.json"
    verify(path, *assets.VOCAB)
    vocab = TypeAdapter(list[str]).validate_json(path.read_bytes(), strict=True)
    if len(vocab) != BLANK or any(not 1 <= len(token) <= 32 for token in vocab):
        raise ValueError("invalid vocabulary")
    return vocab


def recognize(
    signal: Float, spans: voice.Intervals, duration: int, transcribe: Callable[[Float], str]
) -> tuple[IndicSegment, ...]:
    """Preserve the recording clock, including skipped blank or digitally silent windows."""
    lines: list[IndicSegment] = []
    for a, b in voice_windows(spans, duration):
        window = signal[a * 16 : b * 16]
        if not np.any(window):
            continue
        text = transcribe(window).strip()
        if text:
            lines.append(IndicSegment(start=a / 1000, end=b / 1000, text=text))
    return tuple(lines)


def decode(
    request: Request, signal: Float, spans: voice.Intervals, start_ns: int
) -> Response | Failure:
    lang = request.hint
    if (
        lang not in ("ta", "hi")
        or request.variant != "indic"
        or request.revision != assets.REV
        or request.config != configuration(lang)
    ):
        raise ValueError("wrong speech configuration")
    vocab = vocabulary(lang)
    with decoder.worker(lang) as child:

        def transcribe(window: Float) -> str:
            reply = decoder.forward(child, decoder.features(window))
            frames = decoder.steps(reply.payload)
            return decoder.decode(decoder.greedy(frames), vocab)

        lines = recognize(signal, spans, request.length_ms, transcribe)
    if not lines:
        return Failure(error="NO_WORDS")
    return Response(
        language=lang,
        segments=lines,
        speech=spans,
        elapsed_ms=(perf_counter_ns() - start_ns) // 1_000_000,
    )
