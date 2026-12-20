"""Disposable VP9 sources only. No external service, weights or media."""

import hashlib
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from uuid import uuid4

import pytest

from andaaz import stills
from andaaz.frame_bundle import build, job_for
from andaaz.frame_grid import selected
from andaaz.inputs import digest
from andaaz.local import Permit
from andaaz.statements import derive
from andaaz.stills import DISPLAY, MODEL, Proxy, split_jpegs
from andaaz.v1 import Segment, Transcript, parse

ROOT = Path(__file__).resolve().parents[1]
with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(ROOT), *sys.path])
    from scripts import frames, statements


@pytest.fixture
def movie(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    Path("data").mkdir()
    Path("data/sources").symlink_to(ROOT / "data/sources")
    video = tmp_path / "fixture.webm"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=960x540:r=24:d=1",
            "-c:v",
            "libvpx-vp9",
            "-cpu-used",
            "7",
            "-threads",
            "2",
            "-n",
            str(video),
        ],
        timeout=15,
        check=True,
    )
    return video


def document(movie: Path, text: str = "golden brown") -> statements.Input:
    doc = Transcript(
        schema_version="1.0",
        source="HUMAN",
        duration_ms=1000,
        proxy_sha256=digest(movie),
        language="en",
        model_id=None,
        model_revision=None,
        compute_type=None,
        runtime_ms=0,
        segments=(
            Segment(
                segment_id="s0001",
                start_ms=0,
                end_ms=430,
                text=text,
                words=(),
                avg_logprob=None,
                no_speech_prob=None,
            ),
        ),
    )
    permit = Permit(
        authority="owner",
        permission_ref="synthetic local",
        local_processing=True,
        public_use=False,
        credit="synthetic",
        dish="test",
        sha256="1" * 64,
    )
    return statements.Input(permit, "revision", doc)


def test_actual_decode_uses_timestamp_and_aspect_ratio(movie: Path) -> None:
    proxy = Proxy.open(movie, digest(movie), 1000)
    assert proxy.times[:5] == (0, 42, 83, 125, 167)
    assert proxy.qualities(()) == proxy.jpegs((), MODEL) == {}
    wanted = (0, 42, 167, 625)
    assert list(proxy.qualities(wanted)) == list(wanted)
    a, b = proxy.jpegs(wanted, DISPLAY), proxy.jpegs(wanted, MODEL)
    assert set(a) == set(b) == set(wanted)
    for t in wanted:
        assert a[t] != b[t] and b"Exif" not in a[t] and b"Lavc" not in b[t]
        with pytest.raises(ValueError):
            split_jpegs(a[t], (t,), MODEL)
    with pytest.raises(ValueError):
        proxy.jpegs((0,), (640, 360))
    for wrong in ((13,), (42, 0), (42, 42)):
        with pytest.raises(ValueError):
            proxy.qualities(wrong)
    link = Path("link")
    link.symlink_to(movie)
    with pytest.raises(ValueError):
        Proxy.open(link, digest(movie), 1000)
    with pytest.raises(ValueError):
        Proxy.open(movie, digest(movie), 180001)
    with pytest.raises(ValueError):
        Proxy.open(movie, "f" * 64, 1000)


def test_timing_log_and_data_count_must_agree(movie: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    proxy = Proxy.open(movie, digest(movie), 1000)

    def wrong_clock(*_: object, **__: object) -> tuple[bytes, bytes]:
        return b"", b"pts_time:0.043 pos: -1 s:960x540"

    monkeypatch.setattr(stills, "bounded", wrong_clock)
    with pytest.raises(ValueError, match="clock"):
        proxy.qualities((42,))

    def wrong_pixels(*_: object, **__: object) -> tuple[bytes, bytes]:
        return b"", b"pts_time:0.042 pos: -1 s:960x540"

    monkeypatch.setattr(stills, "bounded", wrong_pixels)
    with pytest.raises(ValueError, match="missing"):
        proxy.qualities((42,))


@pytest.mark.parametrize(
    "raw", [b"", b"jpeg", b"\xff\xd8\xff\xd9", b"\xff\xd8\xff\xd9\x00", b"\xff\xd8\xff\xd9" * 2]
)
def test_truncated_and_extra_jpegs(raw: bytes) -> None:
    with pytest.raises(ValueError):
        split_jpegs(raw, (42,), DISPLAY)


def test_tm25_changed_images_metadata_and_proxy_fail_closed(movie: Path) -> None:
    source = document(movie)

    def recheck() -> statements.Input:
        return source

    evidence, fresh = frames.save(source, movie, recheck)
    home = frames.HOME / source.permit.sha256
    (file,) = home.glob("*.zip")
    assert fresh and not home.stat().st_mode & 0o077 and not file.stat().st_mode & 0o077
    original = file.read_bytes()
    (cue,) = evidence.cues
    (frame,) = cue.candidate_frames
    assert selected(cue) == ("READY", ("c01-f01",))
    assert frame.timestamp_ms == 208 and frame.proxy_sha256 == digest(movie)
    assert (frame.width, frame.height) == DISPLAY
    prefix = f"private/{evidence.job_id}/{evidence.run_id}"
    with zipfile.ZipFile(io.BytesIO(original)) as bundle:
        assert parse("candidates", bundle.read(f"{prefix}/candidates.json")) == evidence
        assert json.loads(bundle.read(f"{prefix}/inspection.json"))["cues"]["c01"]["eligible"] == [
            "c01-f01"
        ]
        for key, sha in (
            (frame.storage_key, frame.model_sha256),
            (f"{prefix}/display/{frame.display_asset_id}.jpg", frame.sha256),
        ):
            jpeg = bundle.read(key)
            assert hashlib.sha256(jpeg).hexdigest() == sha
            changed = original.replace(jpeg, jpeg[:20] + bytes([jpeg[20] ^ 1]) + jpeg[21:])
            assert changed != original
            file.write_bytes(changed)
            with pytest.raises(ValueError, match="evidence mismatch"):
                frames.save(source, movie, recheck)
            assert file.read_bytes() == changed
    file.write_bytes(original)
    assert frames.save(source, movie, recheck) == (evidence, False)
    second, created = frames.save(source, movie, recheck, extend=True)
    assert created and second.job_id != evidence.job_id and second.run_id != evidence.run_id
    movie.write_bytes(b"different")
    with pytest.raises(ValueError, match="proxy identity"):
        frames.save(source, movie, recheck)
    assert file.read_bytes() == original


@pytest.mark.parametrize("text", ["ordinary words", "two spoons ghee"])
def test_text_only_source_never_yields_a_view(movie: Path, text: str) -> None:
    source = document(movie, text)
    speech = derive(source.speech, source.job, uuid4())
    run = uuid4()
    result = build(movie, source.speech, speech, source.job, run)
    assert result.evidence.job_id == job_for(speech, False)
    assert result.evidence.run_id == run
    assert all(not c.candidate_frames for c in result.evidence.cues)
    with zipfile.ZipFile(io.BytesIO(result.content)) as archive:
        assert len(archive.namelist()) == 2
    with pytest.raises(ValueError, match="speech evidence"):
        build(movie, source.speech, speech, "j" + "a" * 32, run)


def test_decline_unsafe_inventory_and_source_change(movie: Path) -> None:
    source = document(movie)
    home = frames.HOME / source.permit.sha256
    home.mkdir(mode=0o700, parents=True)
    stranger = home / "foreign.txt"
    stranger.write_bytes(b"x")
    with pytest.raises(ValueError, match="inventory"):
        frames.save(source, movie, lambda: source)
    stranger.unlink()
    (home / ".lock").unlink()
    altered = document(movie, "another statement")

    def changed() -> statements.Input:
        return altered if (home / ".lock").exists() else source

    with pytest.raises(ValueError, match="source changed during extraction"):
        frames.save(source, movie, changed)
    assert not list(home.glob("*.zip"))


def test_extension_only_when_sparse_and_more_usable(
    movie: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from andaaz.frame_bundle import propose
    from andaaz.frame_grid import Quality

    source = document(movie)
    doc = source.speech.model_copy(update={"duration_ms": 30000})
    speech = derive(doc, source.job, uuid4())
    proxy = Proxy(movie, doc.proxy_sha256, tuple(range(0, 30000, 125)))

    def sparse(_: Proxy, ticks: tuple[int, ...]) -> dict[int, Quality]:
        return {
            t: Quality(t, 80, 100 if t in (8000, 13000) else 0, 255 if t == 8000 else 0)
            for t in ticks
        }

    monkeypatch.setattr(Proxy, "qualities", sparse)
    bounds, choices = propose(proxy, speech, 30000, False)["c01"]
    assert bounds == (0, 5430) and all(hint == "LOW" for _, hint in choices)
    widened, more = propose(proxy, speech, 30000, True)["c01"]
    assert widened == (0, 15000) and sum(hint == "OK" for _, hint in more) == 2

    def static(_: Proxy, ticks: tuple[int, ...]) -> dict[int, Quality]:
        return {t: Quality(t, 80, 0, 0) for t in ticks}

    monkeypatch.setattr(Proxy, "qualities", static)
    assert propose(proxy, speech, 30000, True)["c01"][0] == bounds


def test_structural_frame_mutations(movie: Path) -> None:
    source = document(movie)
    speech = derive(source.speech, source.job, uuid4())
    actual = build(movie, source.speech, speech, source.job, uuid4()).evidence
    for key, value in (
        ("proxy_sha256", "f" * 64),
        ("frame_id", "c02-f01"),
        ("timestamp_ms", 1500),
        ("visibility_hint", "FAKE"),
        ("luminance", 257),
        ("blur_score", -1),
        ("width", 0),
    ):
        copy = actual.model_dump(mode="json")
        copy["cues"][0]["candidate_frames"][0][key] = value
        with pytest.raises(ValueError, match="invalid v1"):
            parse("candidates", json.dumps(copy).encode())
