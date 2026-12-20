"""Disposable recordings and bounded synthetic responses for preflight and clock failures."""

import json
from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from andaaz import local
from andaaz import proxy_clock as clock
from andaaz.inputs import digest

VIDEO = dict(
    codec_type="video",
    codec_name="h264",
    start_time="0",
    duration="30",
    width=960,
    height=540,
    time_base="1/30",
)
AUDIO = dict(
    codec_type="audio",
    codec_name="aac",
    sample_rate="48000",
    channels=1,
    start_time="0",
    duration="30",
)
CONTAINER = dict(format_name="mov,mp4", start_time="0", duration="30")
TIMES = clock.limits("30", "0", "30", "0", "30")


def report(*streams: Mapping[str, object], kind: str = "mov") -> bytes:
    return json.dumps({"streams": streams, "format": CONTAINER | {"format_name": kind}}).encode()


def source(path: Path) -> local.LocalSource:
    path.write_bytes(b"fake")
    return local.LocalSource(dish="Test", credit="Test", sha256=digest(path), end_ms=30000)


@pytest.mark.parametrize(
    "raw,error",
    [
        (report(VIDEO), "single audio"),
        (report(VIDEO, AUDIO, AUDIO), "single audio"),
        (report(VIDEO | dict(width=4000), AUDIO), "unsupported tracks"),
        (report(VIDEO | dict(side_data_list=[dict(rotation=45)]), AUDIO), "unsupported tracks"),
        (report(VIDEO, AUDIO | dict(sample_rate="500000")), "unsupported tracks"),
        (report(VIDEO | dict(start_time="1"), AUDIO | dict(start_time="1")), "unsupported tracks"),
        (report(VIDEO | dict(codec_name="vp9"), AUDIO), "invalid encoded"),
        (report(VIDEO, AUDIO | dict(channels=2)), "invalid encoded"),
        (report(VIDEO, AUDIO | dict(duration="30.08")), "invalid encoded"),
        (report(VIDEO, AUDIO | dict(start_time="0.1", duration="29.9")), "invalid encoded"),
    ],
)
def test_reject_malformed_proxy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, raw: bytes, error: str
) -> None:
    # Use valid inputs when it is the simulated encoder's output that is wrong.
    input_bytes = report(VIDEO, AUDIO) if error == "invalid encoded" else raw
    monkeypatch.setattr(clock, "bounded", Mock(side_effect=[(input_bytes, b""), (raw, b"")]))
    monkeypatch.setattr(clock, "_encode", Mock())
    with pytest.raises(ValueError, match=error):
        clock.prepare_proxy(tmp_path / "input", tmp_path, source(tmp_path / "input").sha256)


def test_encoder_and_speech_limits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "input"
    original = source(path)
    with pytest.raises(ValueError, match="mismatched"):
        clock.prepare_proxy(path, tmp_path, "a" * 64)

    def oversized(args: list[str], **kwargs: object) -> tuple[bytes, bytes]:
        if args[0] == "ffprobe":
            return report(VIDEO, AUDIO), b""
        with (tmp_path / clock.PROXY).open("wb") as f:
            f.truncate(40_000_001)
        return b"", b""

    monkeypatch.setattr(clock, "bounded", oversized)
    with pytest.raises(ValueError, match="large proxy"):
        clock.prepare_proxy(path, tmp_path, original.sha256)


def test_decoded_source_clock_and_changed_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "input"
    original = source(path)
    empty = np.zeros(30 * 16000, dtype=np.float32)

    def invoke(args: list[str], **kwargs: object) -> tuple[bytes, bytes]:
        if args[0] == "ffprobe":
            if "-select_streams" in args:
                return json.dumps({"frames": [{"pts": i} for i in range(900)]}).encode(), b""
            return report(VIDEO, AUDIO), b""
        if args[-1] == "-":
            return bytes(2 * len(empty)), b""
        (tmp_path / clock.PROXY).write_bytes(b"fake proxy")
        return b"", b""

    monkeypatch.setattr(clock, "bounded", invoke)
    monkeypatch.setattr(clock, "normalize", Mock())
    monkeypatch.setattr(clock, "pcm", Mock(return_value=empty))
    ready = clock.prepare_proxy(path, tmp_path, original.sha256)
    assert ready.bounds == TIMES and ready.proxy_shift_ms == (None, None, None)

    def replace_source(*_args: object) -> None:
        path.write_bytes(b"changed")

    monkeypatch.setattr(clock, "normalize", Mock(side_effect=replace_source))
    with pytest.raises(ValueError, match="source changed"):
        clock.prepare_proxy(path, tmp_path, original.sha256)
    path.write_bytes(b"fake")
    monkeypatch.setattr(
        clock,
        "bounded",
        Mock(
            side_effect=[
                (report(VIDEO, AUDIO), b""),
                (b"", b""),
                (report(VIDEO, AUDIO), b""),
                (json.dumps({"frames": [{"pts": i} for i in range(900)]}).encode(), b""),
                (b"", b""),
            ]
        ),
    )
    with pytest.raises(ValueError, match="incomplete speech"):
        clock.prepare_proxy(path, tmp_path, original.sha256)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (report(VIDEO, AUDIO, kind="oggx"), "unsupported media"),
        (report(VIDEO | {"width": 4000}), "picture dimensions"),
        (report(VIDEO | dict(tags={"DURATION": "00:61:00"})), "invalid end tag"),
        (
            report({k: v for k, v in VIDEO.items() if k != "duration"}, kind="matroska,webm"),
            "no verified video end",
        ),
    ],
)
def test_guard_picture_tracks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, raw: bytes, message: str
) -> None:
    monkeypatch.setattr(local, "bounded", Mock(return_value=(raw, b"")))
    with pytest.raises(ValueError, match=message):
        local.inspect_tracks(tmp_path / "picture", allow_picture_only=True)


def test_packet_end_wins_over_overstated_webm_duration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    streams = [{k: v for k, v in track.items() if k != "duration"} for track in (VIDEO, AUDIO)]
    raw = report(*streams, kind="matroska,webm").replace(b'"duration": "30"', b'"duration": "34"')
    monkeypatch.setattr(local, "bounded", Mock(return_value=(raw, b"")))
    monkeypatch.setattr(local, "_webm_end", Mock(return_value=31000))
    check = Mock()
    monkeypatch.setattr(local, "probe", check)
    path = tmp_path / "clip"
    assert local.inspect_tracks(path, allow_picture_only=False) == (31000, True)
    check.assert_called_once_with(path, 34000, excerpt_end=31000)


def test_refuse_swapped_source_or_spurious_audio(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "input"
    original = source(path)
    monkeypatch.setattr(local, "transcode", Mock())
    monkeypatch.setattr(local, "inspect_tracks", Mock(return_value=(30000, True)))
    with pytest.raises(ValueError, match="picture-only timeline"):
        local.normalize(path, tmp_path, original, picture_only=True)
    path.write_bytes(b"replacement")
    with pytest.raises(ValueError, match="recording changed"):
        local.normalize(path, tmp_path, original)


def test_refuse_audio_gap_with_surviving_samples(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "input"
    original = source(path)
    monkeypatch.setattr(local, "transcode", Mock())
    monkeypatch.setattr(local, "probe", Mock())
    monkeypatch.setattr(local, "decoded_times", Mock(return_value=tuple(range(720))))
    monkeypatch.setattr(local, "bounded", Mock(return_value=(b"", b"")))
    monkeypatch.setattr(local, "audio_gaps", Mock(return_value=[(700, 800)]))
    monkeypatch.setattr(local, "pcm", Mock(return_value=np.ones(480000, np.float32)))
    with pytest.raises(ValueError, match="unresolved audio"):
        local.normalize(path, tmp_path, original)
    assert not (tmp_path / "audio-gaps.json").exists()


def test_refuse_empty_and_out_of_proxy_speech(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = source(tmp_path / "input")
    monkeypatch.setattr(local, "pcm", Mock(return_value=np.ones(480000, np.float32)))
    monkeypatch.setattr(local.voice, "activity", Mock(return_value=True))
    monkeypatch.setattr(local, "recognize", Mock(return_value=()))
    with pytest.raises(local.NoSpeech, match="no timed"):
        local.speech_with_clocks(tmp_path, original)
    monkeypatch.setattr(
        local, "recognize", Mock(return_value=(SimpleNamespace(text="Test", start=28, end=30.05),))
    )
    with pytest.raises(ValueError, match="outside the proxy"):
        local.speech_with_clocks(tmp_path, original)
