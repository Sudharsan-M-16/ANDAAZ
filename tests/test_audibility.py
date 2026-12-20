"""Audio admission and exact silent-interval rejections use only synthetic samples."""

import numpy as np
import pytest

from andaaz.audibility import gate, inspect_lines, levels
from andaaz.contracts import Asr, Transcript, Utterance
from andaaz.locate import Word

AUDIO = "5" * 64
SOURCE = "1" * 64
PROXY = "0" * 64


def test_duration_weighting_and_threshold_are_exact() -> None:
    # 104 and 103 straddle -50 dBFS for constant 16-bit PCM.
    loud = np.full(480000, 104 / 32768, dtype=np.float32)
    quiet = np.full_like(loud, 103 / 32768)
    assert levels(loud).quiet_samples == 0
    assert levels(quiet).quiet_samples == len(quiet)
    assert gate(quiet) and not gate(loud)
    loud[:432000] = 0
    assert gate(loud)
    assert not gate(loud[320:])
    assert levels(loud[:432001]).quiet_samples == 432000
    assert not gate(np.concatenate((loud, np.ones(1, dtype=np.float32) * 0.1)))
    for invalid in (
        loud[:0],
        loud.reshape(-1, 2),
        np.array([np.nan], dtype=np.float32),
        np.full(42, 2, dtype=np.float32),
    ):
        with pytest.raises(ValueError):
            levels(invalid)


def raw() -> Transcript:
    return Transcript(
        source_sha256=SOURCE,
        provenance=Asr(
            kind="asr",
            engine="faster-whisper",
            version="fixture",
            model="Systran/faster-whisper-small.en",
            revision="f" * 40,
            audio_sha256=AUDIO,
            config_sha256="9" * 64,
        ),
        utterances=tuple(
            Utterance(start_ms=i, end_ms=i + 500, text=f"line {i}")
            for i in (0, 5000, 10000, 15000, 29500)
        ),
    )


def test_filter_only_exact_silence_preserves_reviewable_quiet_and_guard() -> None:
    x = np.zeros(480000, dtype=np.float32)
    x[: 4 * 16000] = 0.3
    x[10000 * 16] = 1 / 32768
    x[15000 * 16 - 1] = 0.6
    report = inspect_lines(x, SOURCE, PROXY, AUDIO, 30000, raw())
    assert [v.reason for v in report.lines] == [
        "KEEP",
        "DIGITAL_SILENCE",
        "QUIET",
        "EDGE",
        "DIGITAL_SILENCE",
    ]
    assert report.lines[-1].end_ms == 30000
    assert report.lines[1].guard_peak == 0 and report.lines[2].peak == 1
    original = raw().utterances
    clocks = tuple((Word(start_ms=s.start_ms, end_ms=s.end_ms, text=s.text),) for s in original)
    selected, words = report.selected(clocks)
    assert selected.utterances == (original[0], original[2], original[3])
    assert words == (clocks[0], clocks[2], clocks[3])
    with pytest.raises(ValueError):
        report.selected(clocks[:-1])
    report.verify(x, SOURCE, PROXY, AUDIO, 30000)
    for key in ("source", "proxy", "audio"):
        changed = report.model_copy(update={key: "e" * 64})
        with pytest.raises(ValueError):
            changed.verify(x, SOURCE, PROXY, AUDIO, 30000)
    x[5300 * 16] = 0.03
    with pytest.raises(ValueError):
        report.verify(x, SOURCE, PROXY, AUDIO, 30000)


def test_no_rejection_for_missing_or_wrong_audio_evidence() -> None:
    x = np.full(480000, 0.5, dtype=np.float32)
    for broken in (x[:-900], x[:-16]):
        with pytest.raises(ValueError):
            inspect_lines(broken, SOURCE, PROXY, AUDIO, 30000, raw())
    for source, audio in (("f" * 64, AUDIO), (SOURCE, "f" * 64)):
        with pytest.raises(ValueError):
            inspect_lines(x, source, PROXY, audio, 30000, raw())
    with pytest.raises(ValueError):
        inspect_lines(x * 0, SOURCE, PROXY, AUDIO, 30000, raw())
