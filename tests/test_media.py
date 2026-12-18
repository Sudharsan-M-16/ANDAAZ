"""Small in-memory and temporary local fixtures. No models or downloads."""

import json
import subprocess
import wave
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pytest

from andaaz import media, speech
from andaaz.contracts import Utterance
from andaaz.inputs import development_source, digest


@dataclass
class StubSegment:
    start: float
    end: float
    text: str


def write_silence(path: Path, *, rate: int = 16000, seconds: int = 1) -> None:
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(rate)
        stream.writeframes(bytes(rate * 2 * seconds))


def test_asr_requires_exact_pcm_format(tmp_path: Path) -> None:
    path = tmp_path / media.AUDIO
    write_silence(path, rate=44100)
    with pytest.raises(ValueError, match="16 kHz"):
        speech.pcm(path, 1000)
    write_silence(path)
    with pytest.raises(ValueError, match="duration"):
        speech.pcm(path, 2000)
    samples = speech.pcm(path, 1000)
    assert samples.dtype == np.float32 and samples.shape == (16000,)
    assert np.all(samples == 0)
    path.write_bytes(path.read_bytes()[:-2])
    with pytest.raises(ValueError, match="truncated"):
        speech.pcm(path, 1000)


def test_whisper_offline_and_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = development_source()
    write_silence(tmp_path / media.AUDIO, seconds=source.length_ms // 1000)
    module = Mock()
    model = module.WhisperModel.return_value
    model.transcribe.return_value = (
        [
            StubSegment(start=1.25, end=2.0, text=" Fry the"),
            StubSegment(start=2.1, end=3.5, text=" onions."),
            StubSegment(start=4.25, end=5.0, text=" Test."),
        ],
        None,
    )
    monkeypatch.setattr(speech, "import_module", Mock(return_value=module))
    monkeypatch.setattr(speech, "speech_model", lambda: tmp_path)
    first = speech.transcribe(tmp_path, source)
    assert first.provenance.kind == "asr"
    assert first.provenance.audio_sha256 == digest(tmp_path / media.AUDIO)
    assert first.utterances[0] == Utterance(start_ms=1250, end_ms=3500, text="Fry the onions.")
    assert speech.transcribe(tmp_path, source) == first
    module.WhisperModel.assert_called_once_with(
        str(tmp_path), device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True
    )
    model.transcribe.assert_called_once()
    assert model.transcribe.call_args.kwargs["word_timestamps"]
    cache = next(tmp_path.glob("asr-*.json"))
    cache.write_text(cache.read_text().replace(source.sha256, "1" * 64))
    with pytest.raises(ValueError, match="mismatch"):
        speech.transcribe(tmp_path, source)


def test_asr_invalid_timing() -> None:
    with pytest.raises(ValueError, match="ASR segment"):
        speech.lines([StubSegment(start=-1.0, end=3.5, text="Invalid")], development_source())


def test_complete_picture_track_required(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    video = {"codec_type": "video", "width": 960, "height": 540, "nb_read_packets": "1536"}
    audio = {"codec_type": "audio"}

    def probe(
        *streams: Mapping[str, object], duration: float = 64, excerpt_end: int | None = None
    ) -> None:
        payload = json.dumps({"streams": streams, "format": {"duration": str(duration)}}).encode()
        mock = Mock(return_value=subprocess.CompletedProcess([], 0, stdout=payload))
        monkeypatch.setattr(subprocess, "run", mock)
        media.probe(tmp_path / "test.webm", 64000, excerpt_end=excerpt_end)
        assert mock.call_args.kwargs["timeout"] == 15

    probe(video, audio)
    with pytest.raises(ValueError, match="audio stream"):
        probe(video)
    with pytest.raises(ValueError, match="dimensions"):
        probe({**video, "width": 40000}, audio)
    with pytest.raises(ValueError, match="duration mismatch"):
        probe(video, audio, duration=70)
    with pytest.raises(ValueError, match="exceeds stream"):
        probe({**video, "tags": {"DURATION": "00:00:45.000"}}, audio, excerpt_end=60000)
    with pytest.raises(ValueError, match="incomplete"):
        probe({**video, "nb_read_packets": "1535"}, audio)


def test_prepare_checks_cache_and_frame_boundaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = development_source()
    path = tmp_path / "untrusted; filename.webm"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(media, "recording", Mock(return_value=path))
    monkeypatch.setattr(media, "probe", Mock())
    monkeypatch.setattr(subprocess, "check_output", Mock(return_value="ffmpeg fixture"))
    calls: list[list[str]] = []

    def encode(args: list[str], *, check: bool, timeout: int) -> None:
        assert check and timeout == 300 and args[0] == "ffmpeg"
        assert args[args.index("-protocol_whitelist") + 1] == "file"
        calls.append(args)
        Path(args[-1]).write_bytes(b"\xff\xd8fixture\xff\xd9")

    monkeypatch.setattr(subprocess, "run", encode)
    folder, metadata = media.prepare(source)
    assert calls[0][calls[0].index("-i") + 1] == str(path)
    assert media.prepare(source) == (folder, metadata)
    assert len(calls) == 2
    samples = media.candidates(folder, source, Utterance(start_ms=1000, end_ms=4000, text="Fry."))
    assert [s.at_ms for s in samples] == [2000, 3000, 3500]
    for args, sample in zip(calls[2:], samples, strict=True):
        assert args[args.index("-ss") + 1] == f"{sample.at_ms}ms"
        assert digest(media.frame_path(folder, sample.at_ms)) == sample.sha256
    with pytest.raises(ValueError, match="sample time"):
        media.candidates(folder, source, Utterance(start_ms=64000, end_ms=66000, text="Outside"))
    (folder / media.AUDIO).write_bytes(b"changed")
    with pytest.raises(ValueError, match="integrity"):
        media.prepare(source)


@pytest.mark.parametrize("content", [b"", b"wrong format", b"\xff\xd8broken", bytes(200001)])
def test_invalid_or_oversized_frames(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "frame.jpg"
    path.write_bytes(content)
    with pytest.raises(ValueError):
        media.read_image(path)


def test_nonzero_excerpt_preserves_audio_origin_and_first_picture() -> None:
    # The first decoded picture on the Jollof cut rounds to frame 1.
    # Without start_time, FFmpeg emits 23 pictures for the first second.
    args = media.video_args(119000)
    assert "fps=24:start_time=0," in args[args.index("-vf") + 1]
    assert args != media.video_args(0)


def test_decoded_grid_rejects_shifted_pictures(monkeypatch: pytest.MonkeyPatch) -> None:
    import json
    from unittest.mock import Mock

    frames = [{"best_effort_timestamp_time": str(i / 24)} for i in range(24)]
    probe = Mock(return_value=json.dumps({"frames": frames}))
    monkeypatch.setattr("subprocess.check_output", probe)
    assert 375 in media.decoded_times(Path("test.webm"), 1000)
    frames[9]["best_effort_timestamp_time"] = "0.416"
    probe.return_value = json.dumps({"frames": frames})
    with pytest.raises(ValueError, match="decoded times"):
        media.decoded_times(Path("test.webm"), 1000)
