"""Owner-only intake stays separate from the two competition releases."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from andaaz.inputs import digest, held_out_source
from andaaz.local import LocalSource, Permit, authorize, inspect_input
from andaaz.pipeline import SNAPSHOT


def permit() -> Permit:
    return Permit(
        authority="owner",
        local_processing=True,
        public_use=False,
        sha256=digest(SNAPSHOT),
        dish="Test",
        credit="Test owner",
        permission_ref="private",
    )


@pytest.mark.parametrize(
    "invalid",
    [
        {"local_processing": False},
        {"public_use": 0},
        {"local_processing": 1},
        {"public_use": True},
        {"authority": "unknown"},
        {"permission_ref": ""},
        {"credit": "bad\ninput"},
        {"dish": " "},
        {"sha256": "0" * 64, "other": True},
    ],
)
def test_require_local_authority(invalid: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Permit.model_validate({**permit().model_dump(), **invalid})


def test_immutable_input_and_reserved_material(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="held-out"):
        authorize(SNAPSHOT, permit().model_copy(update={"sha256": held_out_source().sha256}))
    with pytest.raises(ValueError, match="identity"):
        authorize(SNAPSHOT, permit().model_copy(update={"sha256": "f" * 64}))
    link = tmp_path / "input"
    link.symlink_to(SNAPSHOT.resolve())
    with pytest.raises(ValueError, match="regular"):
        authorize(link, permit())
    authorize(SNAPSHOT, permit())
    with pytest.raises(ValueError):
        inspect_input(SNAPSHOT)
    for end in (29999, 180001):
        with pytest.raises(ValidationError):
            LocalSource(sha256=digest(SNAPSHOT), end_ms=end, dish="not media", credit="Example")


def test_end_is_the_last_complete_frame_boundary() -> None:
    from andaaz.local import complete_ms

    assert complete_ms(110379) == 110375
    assert complete_ms(30000) == 30000
    for duration in range(30000, 31000):
        ms = complete_ms(duration)
        assert 0 <= duration - ms <= 42
        assert round(ms * 24 / 1000) == duration * 24 // 1000


def test_private_envelope_rejects_claim_and_source_drift(tmp_path: Path) -> None:
    import json

    from andaaz.evidence import Result
    from andaaz.local import LocalLesson
    from andaaz.review import Journal

    saved = Result.model_validate_json(SNAPSHOT.read_bytes())
    data = saved.model_dump()
    source = LocalSource(sha256=saved.source.sha256, dish="Test", credit="Test", end_ms=64000)
    data["source"] = source.model_dump()
    private = LocalLesson.model_validate(data)
    assert private.transcript == saved.transcript
    assert Journal(private, tmp_path).history() == ()
    for altered in (
        source.model_copy(update={"end_ms": 30000}),
        source.model_copy(update={"sha256": "0" * 64}),
    ):
        with pytest.raises(ValueError):
            LocalLesson.model_validate({**data, "source": altered.model_dump()})
    with pytest.raises(ValidationError):
        Result.model_validate_json(private.model_dump_json())
    for update in ({"cue": "mix"}, {"candidates": saved.moments[2].candidates}):
        broken = (saved.moments[0].model_copy(update=update), *saved.moments[1:])
        with pytest.raises(ValueError):
            LocalLesson.model_validate({**data, "moments": broken})
    for name, contract in (("private-lesson", LocalLesson), ("permission", Permit)):
        assert (
            json.loads(Path(f"schemas/{name}.schema.json").read_text())
            == contract.model_json_schema()
        )


def test_decode_and_silence_guard(tmp_path: Path) -> None:
    import subprocess

    from andaaz.contracts import Utterance
    from andaaz.local import frames, normalize, speech

    raw = tmp_path / "sample.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=red:size=88x120:r=5",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=16000:cl=mono",
            "-t",
            "30",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(raw),
        ],
        check=True,
        timeout=20,
    )
    assert inspect_input(raw) == 30000
    src = LocalSource(sha256=digest(raw), dish="Test", credit="Test", end_ms=30000)
    grid = normalize(raw, tmp_path, src)
    assert len(grid) == 720 and {0, 125, 5000} <= grid
    with pytest.raises(ValueError, match="no audible"):
        speech(tmp_path, src)
    line = Utterance(start_ms=500, end_ms=3800, text="Testing frame times")
    assert len(frames(tmp_path, src, line, grid)) == 3
    with pytest.raises(ValueError, match="outside"):
        frames(tmp_path, src, line, frozenset())
