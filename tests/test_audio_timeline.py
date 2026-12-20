"""Controlled non-speech packets for local timing checks only."""

import json
import subprocess
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest

from andaaz.inputs import digest
from andaaz.local import MAX_AUDIO_FRAMES, LocalSource, audio_gaps, inspect_input, normalize
from andaaz.media import AUDIO, VIDEO
from andaaz.speech import pcm


@pytest.mark.parametrize("packet", [960, 1024])
def test_audio_gaps_keep_following_samples_on_video_clock(tmp_path: Path, packet: int) -> None:
    raw = tmp_path / "dropped.webm"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-n",
            "-f",
            "lavfi",
            "-i",
            "color=size=96x64:r=12",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=600:sample_rate=48000:samples_per_frame={packet}",
            "-af",
            r"aselect=not(between(t\,9\,9.25)+between(t\,22\,22.16))",
            "-t",
            "31",
            "-c:v",
            "libvpx-vp9",
            "-c:a",
            "libopus",
            str(raw),
        ],
        check=True,
        timeout=20,
    )
    length = inspect_input(raw)
    source = LocalSource(dish="Clock", credit="Test only", sha256=digest(raw), end_ms=length)
    normalize(raw, tmp_path, source)
    audio = pcm(tmp_path / AUDIO, length)
    report = json.loads((tmp_path / "audio-gaps.json").read_bytes())
    assert report["audio_sha256"] == digest(tmp_path / AUDIO)
    # Independently read container packet times. Source filter boundaries
    # move across the two Opus encodings. Test the exact delivered clock.
    packets = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-select_streams",
                "a",
                "-show_entries",
                "packet=pts,duration",
                "-of",
                "json",
                str(tmp_path / VIDEO),
            ],
            timeout=15,
        )
    )["packets"]
    missing = [
        [p["pts"] + p["duration"], q["pts"]]
        for p, q in pairwise(packets)
        if q["pts"] - p["pts"] - p["duration"] > 20
    ]
    assert report["proxy_gaps_ms"] == missing
    for (a, b), (start, end) in zip(
        ((9000, 9250), (22000, 22160)), report["proxy_gaps_ms"], strict=True
    ):
        assert 0 <= start - a < 70 and 0 <= end - b < 70
        assert not np.any(audio[(start + 3) * 16 : (end - 3) * 16])
        assert np.abs(audio[(start - 12) * 16 : (start - 3) * 16]).max() > 0.01
        assert np.abs(audio[(end + 3) * 16 : (end + 12) * 16]).max() > 0.01
        for ms in (start - 300, end + 300):
            assert np.abs(audio[ms * 16 : (ms + 100) * 16]).max() > 0.01
    assert digest(raw) == source.sha256


def test_timestamps_only_authorize_bounded_forward_gaps() -> None:
    assert audio_gaps("0.000,960\n0.021,960\n0.040,960", 60) == []
    assert audio_gaps("0.000,960\n0.190,960", 210) == [(20, 190)]
    for report in (
        "",
        "0.001,960\n0.001,960",
        "0.1,0",
        "0.1,961",
        "0.05,not-a-size",
        "nan,640",
        "0.000,960\n1.900,960",
        "0.000,960\n" * (MAX_AUDIO_FRAMES + 1),
    ):
        with pytest.raises(ValueError):
            audio_gaps(report, 1920)
    with pytest.raises(ValueError, match="unresolved"):
        audio_gaps("0.000,960", 31000)
