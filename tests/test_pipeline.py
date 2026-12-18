"""Offline export and replay tests with small test bytes and no live inference."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from andaaz import main, pipeline
from andaaz.contracts import Asr, Sample, Source, Transcript, Utterance, Visual
from andaaz.evidence import Result, sample_times
from andaaz.inputs import ASR_REVISION, development_source, digest
from andaaz.media import VIDEO, Media, frame_path


def test_recorded_output_matches_catalog_and_retained_receipt() -> None:
    saved = Result.model_validate_json(pipeline.SNAPSHOT.read_bytes())
    assert saved.source == development_source()
    assert saved.transcript.provenance.kind == "asr"
    assert len(saved.moments) == 7
    assert sum(isinstance(m.alignment, Visual) for m in saved.moments) == 6
    assert digest(pipeline.SNAPSHOT) in next(Path("evidence").glob("22363179*.txt")).read_text()


@pytest.fixture
def prepared(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Source, Media]:
    source = development_source()
    video = tmp_path / VIDEO
    video.write_bytes(b"unit test video")
    media = Media(
        source_sha256=source.sha256,
        video_sha256=digest(video),
        audio_sha256="1" * 64,
        config_sha256="2" * 64,
        ffmpeg="unit test",
    )
    transcript = Transcript(
        source_sha256=source.sha256,
        provenance=Asr(
            kind="asr",
            engine="faster-whisper",
            version="test",
            model="Systran/faster-whisper-small.en",
            revision=ASR_REVISION,
            audio_sha256=media.audio_sha256,
            config_sha256="3" * 64,
        ),
        utterances=(
            Utterance(start_ms=1500, end_ms=6500, text="Fry onions & peppers <slowly>."),
            Utterance(start_ms=10000, end_ms=13000, text="Mix for a minute."),
        ),
    )

    def samples(folder: Path, source: Source, line: Utterance) -> tuple[Sample, ...]:
        frames: list[Sample] = []
        for label, at in sample_times(line, source.start_ms):
            path = frame_path(folder, at)
            path.write_bytes(b"\xff\xd8" + label.encode() + b"\xff\xd9")
            frames.append(
                Sample(frame_id=label, at_ms=at, source_sha256=source.sha256, sha256=digest(path))
            )
        return tuple(frames)

    monkeypatch.setattr(pipeline, "prepare", Mock(return_value=(tmp_path, media)))
    monkeypatch.setattr(pipeline, "transcribe", Mock(return_value=transcript))
    monkeypatch.setattr(pipeline, "candidates", samples)
    monkeypatch.setattr(pipeline, "LESSON", tmp_path / "lesson")
    return source, media


def stub() -> Mock:
    provider = Mock()
    provider.info = Result.model_validate_json(pipeline.SNAPSHOT.read_bytes()).provider
    provider.choose = AsyncMock(
        side_effect=[
            '{"choice":{"kind":"visual","frame_id":"B","observation":"Bubbles cover the surface."}}',
            '{"choice":{"kind":"abstain","reason":"unclear"}}',
        ]
    )
    return provider


def test_offline_pipeline_and_replay(
    prepared: tuple[Source, Media], monkeypatch: pytest.MonkeyPatch
) -> None:
    source, _ = prepared
    mock = stub()
    monkeypatch.setattr("andaaz.strands_local.StrandsLocal", Mock(return_value=mock))
    main(["process"])
    destination = pipeline.LESSON
    assert mock.choose.await_count == 2
    assert len(list(destination.glob("*.jpg"))) == 6
    assert (
        "00:00:01.500 --> 00:00:06.500\nFry onions &amp; peppers &lt;slowly&gt;."
        in (destination / "captions.vtt").read_text()
    )
    credits = (destination / "CREDITS.txt").read_text()
    assert all(
        s in credits
        for s in [
            source.title,
            source.creator,
            source.original_url,
            source.license.url,
            source.transformations,
        ]
    )
    path = destination / "result.json"
    original = path.read_bytes()
    assert Result.model_validate_json(original).moments[1].alignment.kind == "abstain"
    monkeypatch.setattr(pipeline, "SNAPSHOT", path)
    monkeypatch.setattr(pipeline, "transcribe", Mock(side_effect=AssertionError("must not run")))
    monkeypatch.setattr(
        "andaaz.strands_local.StrandsLocal", Mock(side_effect=AssertionError("must not run"))
    )
    main(["replay"])
    assert path.read_bytes() == original
    with pytest.raises(ValueError, match="different source"):
        pipeline.replay(source.model_copy(update={"sha256": "9" * 64}))
    monkeypatch.setattr(pipeline, "candidates", Mock(return_value=()))
    with pytest.raises(ValueError, match="replayed frames"):
        main(["replay"])


def test_export_checks_files(prepared: tuple[Source, Media], tmp_path: Path) -> None:
    source, media = prepared
    result = asyncio.run(pipeline.process(source, stub()))
    destination = tmp_path / "altered"
    with pytest.raises(ValueError, match="prepared media"):
        pipeline.export(
            result, tmp_path, media.model_copy(update={"audio_sha256": "e" * 64}), destination
        )
    frame_path(tmp_path, result.moments[0].candidates[0].at_ms).write_bytes(b"changed")
    with pytest.raises(ValueError, match="frame changed"):
        pipeline.export(result, tmp_path, media, destination)
    (tmp_path / VIDEO).write_bytes(b"changed")
    with pytest.raises(ValueError, match="video changed"):
        pipeline.export(result, tmp_path, media, destination)
    assert not (destination / "result.json").exists()


def test_failed_processing_cannot_report_success(
    prepared: tuple[Source, Media], monkeypatch: pytest.MonkeyPatch
) -> None:
    mock = stub()
    mock.choose = AsyncMock(side_effect=TimeoutError())
    monkeypatch.setattr("andaaz.strands_local.StrandsLocal", Mock(return_value=mock))
    with pytest.raises(SystemExit, match="Incomplete"):
        main(["process"])
    saved = Result.model_validate_json((pipeline.LESSON / "result.json").read_bytes())
    assert all(m.alignment.kind == "unavailable" for m in saved.moments)


def test_acquisition_is_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    recording = Mock(return_value="verified")
    model = Mock(return_value="verified")
    monkeypatch.setattr("andaaz.inputs.recording", recording)
    monkeypatch.setattr("andaaz.inputs.speech_model", model)
    main(["source"])
    recording.assert_called_once_with(development_source(), download=True)
    model.assert_not_called()
    main(["acquire"])
    model.assert_called_once_with(download=True)
