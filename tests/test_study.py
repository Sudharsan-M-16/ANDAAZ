import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from andaaz.contracts import Utterance
from andaaz.evidence import Result
from andaaz.inputs import development_source, held_out_source
from andaaz.media import Media
from andaaz.pipeline import SNAPSHOT
from andaaz.scoring import Annotation, Identity, Scores, Sheet
from andaaz.strands_local import StrandsLocal
from andaaz.study import Control, Freeze, Run, freeze, text_control


def test_exported_schemas_are_current() -> None:
    for stem, model in {
        "annotation": Sheet,
        "freeze": Freeze,
        "scores": Scores,
        "run": Run,
        "lesson": Result,
    }.items():
        assert (
            json.loads(Path(f"schemas/{stem}.schema.json").read_text()) == model.model_json_schema()
        )


LINE = Utterance(start_ms=1000, end_ms=4000, text="Stir in about a cup of stock.")


@pytest.mark.parametrize(
    ("answer", "status"),
    [
        (OSError(), "error"),
        (TimeoutError(), "timeout"),
        (ValueError(), "invalid"),
        ("{", "invalid"),
        ("x" * 1025, "invalid"),
        ('{"measures":[],"measures":["a cup"]}', "invalid"),
        ('{"measures":[],"command":"do something"}', "invalid"),
    ],
)
def test_text_failure_is_not_a_valid_abstention(
    tmp_path: Path, answer: str | Exception, status: str
) -> None:
    provider = Mock(spec=StrandsLocal)
    provider.text_only = (
        AsyncMock(side_effect=answer)
        if isinstance(answer, Exception)
        else AsyncMock(return_value=answer)
    )
    result = asyncio.run(text_control(provider, LINE, tmp_path / "control"))
    provider.text_only.assert_awaited_once_with(LINE)
    assert result.status == status and result.measures is None


def test_text_control_keeps_raw_locally_and_scores_fabrication(tmp_path: Path) -> None:
    provider = Mock(spec=StrandsLocal)
    raw = '{"measures":["about a cup","five grams"]}'
    provider.text_only = AsyncMock(return_value=raw)
    path = tmp_path / "control"
    result = asyncio.run(text_control(provider, LINE, path))
    assert result.measures and result.measures.unsupported == result.measures.not_quoted == 1
    assert path.read_text() == raw and "five grams" not in result.model_dump_json()
    with pytest.raises(FileExistsError):
        asyncio.run(text_control(provider, LINE, path))
    with pytest.raises(ValueError):
        Control(status="timeout", measures=result.measures)


def test_freeze_is_bound_to_one_source_clip_and_labels(tmp_path: Path) -> None:
    source = held_out_source()
    clip = "0" * 64
    sample = Sheet(
        manifest=Identity(
            source=source.sha256, video=clip, start=source.start_ms, end=source.end_ms
        ),
        origin="provisional-ai",
        rows=(
            Annotation(
                quote=LINE.text,
                start=1000,
                end=4000,
                visible="none",
                targets=(),
                measures=("about a cup",),
                unknown=False,
            ),
        ),
    )
    labels = tmp_path / "sheet"
    labels.write_text(sample.model_dump_json())
    media = Media(
        source_sha256=source.sha256,
        video_sha256=clip,
        audio_sha256="a" * 64,
        config_sha256="c" * 64,
        ffmpeg="unit",
    )
    provider = Result.model_validate_json(SNAPSHOT.read_bytes()).provider
    fixed = freeze(source, media, provider, labels, "0" * 40, "unit")
    assert fixed.origin == "provisional-ai" and fixed.references == 1
    assert "src/andaaz/scoring.py" in fixed.files
    with pytest.raises(ValueError, match="wrong evaluation"):
        freeze(development_source(), media, provider, labels, "0" * 40, "unit")
    with pytest.raises(ValueError, match="another excerpt"):
        freeze(
            source,
            media.model_copy(update={"video_sha256": "b" * 64}),
            provider,
            labels,
            "0" * 40,
            "unit",
        )
