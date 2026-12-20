"""Disposable media process fixtures. No owner inputs, recording, or model."""

import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from andaaz import local
from andaaz.inputs import digest
from andaaz.media import AUDIO, VIDEO


def executable(tmp_path: Path, patch: pytest.MonkeyPatch, name: str, script: str) -> None:
    binary = tmp_path / name
    binary.write_text(f"#!{sys.executable}\nimport sys, os\n" + script)
    binary.chmod(0o700)
    patch.setenv("PATH", str(tmp_path) + os.pathsep + os.defpath)


def picture(tmp_path: Path) -> tuple[Path, local.LocalSource]:
    source = tmp_path / "recording"
    source.write_bytes(b"generated test source")
    return source, local.LocalSource(
        sha256=digest(source), credit="Test only", dish="Test", end_ms=30000
    )


def stream_report() -> str:
    return json.dumps(
        dict(
            format=dict(duration="30.000"),
            streams=[
                dict(codec_type="audio"),
                dict(codec_type="video", width=960, height=540, nb_read_packets="720"),
            ],
        )
    )


def clock_report() -> str:
    return json.dumps(
        dict(frames=[dict(best_effort_timestamp_time=f"{i / 24:.6f}") for i in range(720)])
    )


@pytest.mark.parametrize("clock", [True, False])
@pytest.mark.parametrize("stream", [1, 2])
def test_reject_excess_output_even_after_valid_probe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clock: bool, stream: int
) -> None:
    source, _ = picture(tmp_path)
    report = clock_report() if clock else stream_report()
    extra = 600_000 if stream == 1 else 130_000
    executable(
        tmp_path,
        monkeypatch,
        "ffprobe",
        f"print({report!r},flush=True)\nos.write({stream},b' '*{extra})",
    )
    with pytest.raises(ValueError, match="excessive"):
        if clock:
            local.decoded_times(source, 30000)
        else:
            local.probe(source, 30000)


@pytest.mark.parametrize(
    "script",
    [
        "open(sys.argv[-1],'wb').write(b'truncated');sys.exit(1)",
        "open(sys.argv[-1],'wb').write(b'truncated');os.write(2,b'e'*130000)",
        "open(sys.argv[-1],'wb').write(b'truncated');os.write(1,b'x')",
        "open(sys.argv[-1],'wb').write(b'x'*200001)",
        "open(sys.argv[-1],'wb').write(b'not a jpeg')",
        "sys.exit(0)",
    ],
)
def test_failed_transcode_leaves_no_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: str
) -> None:
    executable(tmp_path, monkeypatch, "ffmpeg", script)
    source, _ = picture(tmp_path)
    original = set(tmp_path.iterdir())
    with pytest.raises((subprocess.SubprocessError, ValueError)):
        local.transcode(source, tmp_path / "frame-10.jpg", 10, "-frames:v", "1")
    assert set(tmp_path.iterdir()) == original


def test_existing_link_does_not_redirect_encoder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable(tmp_path, monkeypatch, "ffmpeg", "open(sys.argv[-1],'wb').write(b'edited')")
    source, meta = picture(tmp_path)
    target = tmp_path / VIDEO
    target.symlink_to(source)
    with pytest.raises((ValueError, FileExistsError)):
        local.transcode(source, target, 0)
    assert digest(source) == meta.sha256 and target.is_symlink()


def test_audio_failure_drops_the_whole_uncommitted_derivative(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, meta = picture(tmp_path)

    def encode(_path: Path, dest: Path, *_args: object) -> None:
        dest.write_bytes(b"partial data")
        if dest.name == AUDIO:
            raise subprocess.TimeoutExpired("ffmpeg", 1)

    monkeypatch.setattr(local, "transcode", encode)
    monkeypatch.setattr(local, "probe", Mock())
    monkeypatch.setattr(local, "decoded_times", Mock(return_value=frozenset({0})))
    monkeypatch.setattr(local, "bounded", Mock(return_value=(b"", b"")))
    monkeypatch.setattr(local, "audio_gaps", Mock(return_value=[]))
    before = set(tmp_path.iterdir())
    with pytest.raises(subprocess.TimeoutExpired):
        local.normalize(source, tmp_path, meta)
    assert set(tmp_path.iterdir()) == before and digest(source) == meta.sha256


def test_second_probe_rejects_ambiguous_track_or_clock_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from andaaz import private_media

    path = tmp_path / "clip"
    good = stream_report()
    for payload in (
        good.replace('"duration":', '"duration": "33", "duration":'),
        good.replace('"audio"', '"video"'),
        good.replace("960", "4000"),
        good.replace("30.000", "31.000"),
        good.replace("720", "719"),
        good.replace('"audio"', '"audio", "tags": {"DURATION":"00:00:28.0"}'),
        "{}",
    ):
        monkeypatch.setattr(private_media, "bounded", Mock(return_value=(payload.encode(), b"")))
        with pytest.raises(ValueError):
            local.probe(path, 30000)
    good = clock_report()
    for payload in (
        good.replace("0.041667", "0.005000"),
        good.replace('"frames":', '"frames": [], "frames":'),
        "{}",
        '{"frames":[]}',
    ):
        monkeypatch.setattr(private_media, "bounded", Mock(return_value=(payload.encode(), b"")))
        with pytest.raises(ValueError):
            local.decoded_times(path, 30000)
    with pytest.raises(ValueError):
        local.decoded_times(path, 180001)


def test_commit_rollback_preserves_unrelated_owner_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, meta = picture(tmp_path)
    original = tmp_path / AUDIO
    original.write_bytes(b"previous approved bytes")

    def staged(
        _path: Path, folder: Path, _source: local.LocalSource, *, picture_only: bool
    ) -> frozenset[int]:
        assert not picture_only
        (folder / VIDEO).write_bytes(b"new video")
        (folder / AUDIO).write_bytes(b"new audio")
        return frozenset({0})

    monkeypatch.setattr(local, "_normalize", staged)
    before = set(tmp_path.iterdir())
    with pytest.raises(FileExistsError):
        local.normalize(source, tmp_path, meta)
    assert set(tmp_path.iterdir()) == before and original.read_bytes() == b"previous approved bytes"


def test_changed_input_during_audio_is_not_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, meta = picture(tmp_path)

    def staged(
        _path: Path, folder: Path, _source: local.LocalSource, *, picture_only: bool
    ) -> frozenset[int]:
        assert not picture_only
        (folder / VIDEO).write_bytes(b"new video")
        (folder / AUDIO).write_bytes(b"new audio")
        source.write_bytes(b"substitute")
        return frozenset({0})

    monkeypatch.setattr(local, "_normalize", staged)
    before = set(tmp_path.iterdir())
    with pytest.raises(ValueError, match="recording changed"):
        local.normalize(source, tmp_path, meta)
    assert set(tmp_path.iterdir()) == before and source.read_bytes() == b"substitute"
