"""Opt-in local codec and browser check using only generated color bands and pulses."""

import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import numpy as np
import pytest

from andaaz.contracts import Utterance
from andaaz.editions import Document, Edit, Passage, Position
from andaaz.inputs import digest
from andaaz.local import Permit
from andaaz.media import AUDIO, VIDEO
from andaaz.proxy_clock import PROXY
from andaaz.speech import pcm

ROOT = Path(__file__).resolve().parents[1]
with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(ROOT), *sys.path])
    from scripts import editions, ingest, retire


def generate(delayed_video: bool = False) -> tuple[Path, Permit]:
    for name in ("scripts", "frontend", "data/sources"):
        path = Path(name)
        path.parent.mkdir(exist_ok=True, parents=True)
        path.symlink_to(ROOT / name, target_is_directory=True)
    inbox = ingest.INBOX
    inbox.mkdir(mode=0o700, parents=True)
    target = inbox / "recording"
    # Time markers in a centered band. The other two bands identify the orientation.
    marks = "between(t,2,2.18)+between(t,5.5,5.68)+between(t,29.5,29.68)"
    video = (
        "color=c=black:s=160x90:r=60:d=31,"
        "drawbox=x=0:y=0:w=45:h=90:color=red:t=fill,"
        "drawbox=x=115:y=0:w=45:h=90:color=blue:t=fill,"
        f"drawbox=x=45:y=0:w=70:h=90:color=white:t=fill:enable='{marks}',"
        "select='not(mod(n,2))+not(mod(n,3))+eq(n,1859)'"
    )
    audio = "aevalsrc='0.4*sin(2*PI*440*t)*(between(t,0.03,0.2)+between(t,12,12.23)+between(t,29,29.19))':s=48000:d=31"
    cli = ["ffmpeg", "-nostdin", "-n", "-v", "error"]
    subprocess.run(
        [
            *cli,
            "-itsoffset",
            "0.25" if delayed_video else "0",
            "-f",
            "lavfi",
            "-i",
            video,
            "-itsoffset",
            "0" if delayed_video else "0.35",
            "-f",
            "lavfi",
            "-i",
            audio,
            "-threads",
            "1",
            "-c:v",
            "libx264",
            "-bf",
            "0",
            "-fps_mode",
            "passthrough",
            "-c:a",
            "pcm_s16le",
            "fixture.mov",
        ],
        timeout=20,
        check=True,
    )
    subprocess.run(
        [
            *cli,
            "-display_rotation:v:0",
            "90",
            "-i",
            "fixture.mov",
            "-map",
            "0",
            "-c",
            "copy",
            "-f",
            "mov",
            str(target),
        ],
        timeout=12,
        check=True,
    )
    permit = Permit(
        authority="owner",
        permission_ref="Generated synthetic check",
        local_processing=True,
        public_use=False,
        credit="Synthetic pattern",
        dish="Local clock test",
        sha256=digest(target),
    )
    (inbox / "permission.json").write_text(permit.model_dump_json())
    return target, permit


def bands(path: Path) -> tuple[list[int], list[int]]:
    data = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "frame=pts_time",
                "-of",
                "json",
                str(path),
            ],
            timeout=15,
        )
    )
    timestamps = [round(float(f["pts_time"]) * 1000) for f in data["frames"]]
    rgb = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-threads",
            "1",
            "-vf",
            "scale=48:54",
            "-fps_mode",
            "passthrough",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        ],
        timeout=20,
    )
    frames = np.frombuffer(rgb, dtype=np.uint8).reshape(len(timestamps), 54, 48, 3)
    assert frames[22, 5, 24, 2] > 185 and frames[22, 48, 24, 0] > 185
    bright = frames[:, 27, 24, 1] > 180
    changes = np.nonzero(bright[1:] != bright[:-1])[0] + 1
    return timestamps, [timestamps[int(i)] for i in changes]


@pytest.mark.parametrize("late_picture", [False, True])
def test_rotated_vfr_on_both_sides_of_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, late_picture: bool
) -> None:
    monkeypatch.chdir(tmp_path)
    raw, permit = generate(late_picture)
    monkeypatch.setattr(sys, "argv", ["editions", "proxy", "--manual"])
    assert editions.main() == 0
    meta = editions.recorded(permit)
    clock = meta.clock
    assert clock and clock.rotation == 90 and clock.source == permit.sha256
    assert clock.bounds.audio_start_ms == (-250 if late_picture else 350)
    assert clock.bounds.frames == 930
    folder = editions.MANUAL / permit.sha256
    assert digest(folder / PROXY) == clock.proxy and digest(raw) == permit.sha256
    assert editions.main() == 0 and editions.recorded(permit) == meta
    pts, original = bands(raw)
    assert len(set(np.diff(pts).tolist())) >= 2 and len(original) == 6
    canonical, first = bands(folder / PROXY)
    assert canonical == [round(n * 1000 / 30) for n in range(930)]
    playback, second = bands(folder / VIDEO)
    assert len(playback) == 744
    errors = [abs(x - y) for x, y in zip(original, first, strict=True)]
    replay = [abs(x - y) for x, y in zip(original, second, strict=True)]
    assert max(errors) <= 34 and max(replay) <= 75
    wave = pcm(folder / AUDIO, meta.end_ms)
    loud = np.nonzero(np.abs(wave) > 0.1)[0]
    onsets = [int(loud[0]), *(int(loud[i + 1]) for i in np.nonzero(np.diff(loud) > 400)[0])]
    expected = [n + (0 if late_picture else 350) for n in (30, 12000, 29000)]
    offsets = [round(frame / 16) - t for frame, t in zip(onsets, expected, strict=True)]
    assert max(abs(v) for v in offsets) <= 25
    print(
        "Audio origin ms",
        clock.bounds.audio_start_ms,
        "CFR frames",
        len(canonical),
        "transition error ms",
        errors,
        "playback error ms",
        replay,
        "PCM error ms",
        offsets,
        "sync ms",
        clock.proxy_shift_ms,
        clock.playback_shift_ms,
        flush=True,
    )
    if not late_picture:
        p = editions.project(permit, manual=True, prepare_path=raw)
        for i, action in enumerate(
            (
                Document(
                    operation="NOTES",
                    language="en",
                    paragraphs=(
                        Passage(
                            line=Utterance(
                                start_ms=2000, end_ms=6100, text="Synthetic time marker."
                            )
                        ),
                    ),
                ),
                Position(operation="REPLAY", line=1, at_ms=5500),
            )
        ):
            p.edits.apply(
                Edit(
                    binding=p.binding.key,
                    expected_revision=i,
                    request_id=str(uuid4()),
                    reason="Synthetic clock test",
                    action=action,
                )
                .model_dump_json()
                .encode()
            )
        local = editions.render(raw, p)
        subprocess.run(
            ["node", "scripts/product/proxy-clock.mjs", str(local)], check=True, timeout=45
        )
        plan = retire.preview()
        assert folder / PROXY in {item.path for item in plan.files}
        assert retire.apply(plan.confirmation) == len(plan.files) and not folder.exists()
        assert digest(raw) == permit.sha256
        with pytest.raises(ValueError):
            editions.prepare(raw, permit, canonical=True)
    else:
        with (folder / PROXY).open("ab") as target:
            target.write(b"changed")
        with pytest.raises(ValueError):
            editions.recorded(permit)


def test_failed_encoding_has_no_visible_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    raw, permit = generate()
    before = digest(raw)

    def failure(path: Path, stage: Path, source_hash: str) -> None:
        assert path == raw and source_hash == before
        (stage / PROXY).write_bytes(b"partial output")
        raise subprocess.TimeoutExpired("ffmpeg", 90)

    monkeypatch.setattr(editions, "prepare_proxy", failure)
    monkeypatch.setattr(sys, "argv", ["editions", "proxy", "--manual"])
    assert editions.main() == 2
    assert [f.name for f in editions.MANUAL.iterdir()] == [".lock"]
    assert digest(raw) == permit.sha256 == before
    # A false permit must be caught before the encoder.
    with pytest.raises(ValueError, match="identity mismatch"):
        editions.prepare(raw, permit.model_copy(update={"sha256": "0" * 64}), canonical=True)
