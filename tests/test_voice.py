from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from andaaz import voice


def test_vad_admission_keeps_all_samples_and_checks_asset_before_loading(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    data = np.linspace(-0.5, 0.5, 16_000, dtype=np.float32)
    before = data.copy()
    calls: list[str] = []
    file = tmp_path / "silero_vad_v6.onnx"
    file.write_bytes(b"wrong")
    monkeypatch.setattr(voice, "weights", lambda: file)

    def process(audio: object, **kwargs: object) -> list[dict[str, int]]:
        assert audio is data and kwargs == {"sampling_rate": 16000, **voice.OPTIONS}
        return [{"start": 1500, "end": 6001}]

    def engine(name: str) -> SimpleNamespace:
        calls.append(name)
        return SimpleNamespace(get_speech_timestamps=process, get_assets_path=lambda: str(tmp_path))

    monkeypatch.setattr(voice, "import_module", engine)
    with pytest.raises(ValueError, match="weight"):
        voice.activity(data)
    assert calls == []
    monkeypatch.setattr(voice, "VAD_SHA256", voice.digest(file))
    assert voice.activity(data) == ((1500, 6001),)
    assert calls == ["faster_whisper.vad"]
    np.testing.assert_array_equal(data, before)
    for invalid in [
        [{"start": -1, "end": 10000}],
        [{"start": 8000, "end": 8001}],
        [{"start": 0, "end": 16001}],
        [{"start": False, "end": 8500}],
        [{"start": 0, "end": 8000}, {"start": 7000, "end": 14000}],
    ]:
        with pytest.raises(ValueError):
            voice.intervals(invalid, 16000)
    assert voice.intervals([], 16000) == ()


def test_voice_input_is_finite_mono_and_bounded() -> None:
    for bad in (
        np.zeros((12, 12), dtype=np.float32),
        np.full(100, np.nan, dtype=np.float32),
        np.zeros(0, dtype=np.float32),
        np.zeros(181 * 16_000, dtype=np.float32),
    ):
        with pytest.raises(ValueError):
            voice.activity(bad)


def test_private_no_voice_blocks_recognizer_before_any_transcript(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from andaaz import local

    source = local.LocalSource(dish="Test", credit="Test", sha256="a" * 64, end_ms=30000)
    samples = np.full(480000, 0.03, dtype=np.float32)

    def audio(*_: object) -> object:
        return samples

    def empty(*_: object) -> tuple[()]:
        return ()

    monkeypatch.setattr(local, "pcm", audio)
    monkeypatch.setattr(voice, "activity", empty)

    def unavailable(_: object) -> None:
        pytest.fail("no voice reached recognizer")

    monkeypatch.setattr(local, "recognize", unavailable)
    with pytest.raises(ValueError, match="no speech detected"):
        local.speech_with_clocks(tmp_path, source)
    assert not list(tmp_path.iterdir())

    def voice_present(_: object) -> voice.Intervals:
        return ((0, 5000),)

    monkeypatch.setattr(voice, "activity", voice_present)
    monkeypatch.setattr(local, "recognize", empty)
    with pytest.raises(ValueError, match="no timed speech recognized"):
        local.speech_with_clocks(tmp_path, source)
