"""Process the reviewed recording and export a self-contained local lesson."""

import html
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from andaaz.alignment import VisionProvider, select
from andaaz.contracts import Asr, Moment, Source, Transcript, Unavailable, Visual
from andaaz.evidence import Result, detect
from andaaz.inputs import ASR_REVISION, digest
from andaaz.media import VIDEO, Media, candidates, frame_path, prepare
from andaaz.speech import transcribe

LESSON = Path("frontend/public/lesson")
SNAPSHOT = Path("docs/evaluation/phase1-result.json")


def _timestamp(ms: int) -> str:
    seconds, fraction = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    return f"00:{minutes:02}:{seconds:02}.{fraction:03}"


def captions(transcript: Transcript, offset: int) -> str:
    cues = ["WEBVTT"]
    for line in transcript.utterances:
        start = _timestamp(line.start_ms - offset)
        end = _timestamp(line.end_ms - offset)
        text = html.escape(" ".join(line.text.split()), quote=False)
        cues.append(f"{start} --> {end}\n{text}")
    return "\n\n".join(cues) + "\n"


def export(result: Result, folder: Path, media: Media, destination: Path) -> Path:
    source = result.source
    asr = result.transcript.provenance
    if (
        media.source_sha256 != source.sha256
        or result.video_sha256 != media.video_sha256
        or not isinstance(asr, Asr)
        or asr.revision != ASR_REVISION
        or asr.audio_sha256 != media.audio_sha256
    ):
        raise ValueError("lesson does not match the prepared media and ASR")
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as scratch:
        tmp = Path(scratch)
        shutil.copyfile(folder / VIDEO, tmp / VIDEO)
        if digest(tmp / VIDEO) != result.video_sha256:
            raise ValueError("video changed before export")
        for moment in result.moments:
            for sample in moment.candidates:
                target = frame_path(tmp, sample.at_ms)
                shutil.copyfile(frame_path(folder, sample.at_ms), target)
                if digest(target) != sample.sha256:
                    raise ValueError("frame changed before export")
        (tmp / "captions.vtt").write_text(captions(result.transcript, source.start_ms))
        (tmp / "CREDITS.txt").write_text(
            f"{source.title} by {source.creator}\n{source.original_url}\n{source.commons_url}\n"
            f"{source.license.id} · {source.license.url}\n"
            f"Source interval [{source.start_ms}, {source.end_ms}) ms. {source.transformations}\n"
            f"Automatic speech transcription by {asr.engine}. Visual selection by "
            f"{result.provider.model} via {result.provider.route}. AI can make mistakes.\n"
        )
        for file in tmp.iterdir():
            file.replace(destination / file.name)
        # Publish the result last, after all referenced bytes have been checked.
        record = tmp / "result.json"
        record.write_text(result.model_dump_json(indent=2) + "\n")
        record.replace(destination / record.name)
    path = destination / "result.json"
    print(f"lesson={path} sha256={digest(path)}")
    return path


def replay(source: Source) -> None:
    saved = Result.model_validate_json(SNAPSHOT.read_bytes())
    if saved.source != source:
        raise ValueError("recorded lesson is for a different source")
    folder, media = prepare(source)
    for moment in saved.moments:
        line = saved.transcript.utterances[moment.utterance_index]
        if candidates(folder, source, line) != moment.candidates:
            raise ValueError("replayed frames differ from the recorded run")
    export(saved, folder, media, LESSON)


async def process(source: Source, provider: VisionProvider) -> Result:
    folder, media = prepare(source)
    print(f"media={folder} {media.model_dump_json()}", flush=True)
    transcript = transcribe(folder, source)
    print(f"utterances={len(transcript.utterances)} {transcript.provenance.model_dump_json()}")
    print(f"vision={provider.info.model_dump_json()}", flush=True)
    moments: list[Moment] = []
    for step in detect(transcript):
        line = transcript.utterances[step.utterance_index]
        samples = candidates(folder, source, line)
        answer, key, calls = await select(provider, folder, line, samples)
        moment = Moment(
            cue=step.cue,
            utterance_index=step.utterance_index,
            amounts=step.amounts,
            candidates=samples,
            alignment=answer,
        )
        moments.append(moment)
        print(f"{step.cue} key={key} calls={calls} {answer.model_dump_json()}", flush=True)
    result = Result(
        schema_version=1,
        source=source,
        video_sha256=media.video_sha256,
        transcript=transcript,
        provider=provider.info,
        moments=tuple(moments),
    )
    selected = sum(isinstance(m.alignment, Visual) for m in moments)
    failures = sum(isinstance(m.alignment, Unavailable) for m in moments)
    print(
        f"cues={len(moments)} selected={selected} abstained={len(moments) - selected - failures} failures={failures}"
    )
    export(result, folder, media, LESSON)
    return result
