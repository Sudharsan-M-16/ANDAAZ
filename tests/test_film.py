"""The local command, approved cut and visible trace are all mandatory."""

import importlib.util
from pathlib import Path

import pytest

from andaaz.proof import Proof

spec = importlib.util.spec_from_file_location("check_film", Path("scripts/check_film.py"))
assert spec and spec.loader
film = importlib.util.module_from_spec(spec)
spec.loader.exec_module(film)


def test_film_cannot_substitute_the_previous_development_run_or_changed_output(
    tmp_path: Path,
) -> None:
    log = Path("evidence") / f"{film.COMMAND}.txt"
    original = Proof.model_validate_json(film.TRACE.read_bytes())
    film.check_command(original, log)
    archive = Proof.model_validate_json(Path("docs/evaluation/strands-proof.json").read_bytes())
    with pytest.raises(ValueError, match="filmed turn"):
        film.check_command(archive, log)
    fake = tmp_path / "changed.txt"
    fake.write_text(log.read_text().replace("FRESH", "CACHED"))
    with pytest.raises(ValueError, match="filmed stdout"):
        film.check_command(original, fake)


def test_caption_edits_require_review() -> None:
    approved: str = film.CAPTIONS.read_text()
    film.verify_captions(approved)
    with pytest.raises(ValueError, match="differ"):
        film.verify_captions(
            approved.replace("provisional", "independent").replace("Provisional", "Independent")
        )


def test_visible_output_tolerates_rounding_but_rejects_a_missing_region() -> None:
    frame = bytes(960 * 450)
    assert film.compare(frame, bytes([2]) * len(frame)) == 2
    with pytest.raises(ValueError, match="visible"):
        film.compare(frame, b"\xff" * 960 + frame[960:])
    with pytest.raises(ValueError, match="missing"):
        film.compare(frame, b"")


def test_a_mismatched_audio_track_or_overlong_export_blocks_review() -> None:
    video = {
        "codec_name": "h264",
        "width": "1920",
        "height": "1080",
        "r_frame_rate": "25/1",
        "pix_fmt": "yuv420p",
        "nb_frames": "4330",
        "duration": "173.2",
    }
    audio = {"codec_name": "aac", "channels": "2", "sample_rate": "48000", "duration": "173.2"}
    film.video_info([video, audio])
    for invalid in (
        [video],
        [video, audio | {"duration": "90"}],
        [video | {"duration": "180"}, audio | {"duration": "180"}],
    ):
        with pytest.raises(ValueError):
            film.video_info(invalid)
