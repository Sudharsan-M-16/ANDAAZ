"""Development regression on the frozen lesson. No new vision decisions."""

import os
from pathlib import Path

from andaaz.cache import load, store
from andaaz.evidence import Result
from andaaz.inputs import digest
from andaaz.media import AUDIO
from andaaz.pipeline import SNAPSHOT

from .media import BASE
from .profile import Decode, decode, provenance


def lesson(*, allow_asr: bool = False) -> Decode:
    original = Result.model_validate_json(SNAPSHOT.read_bytes())
    asr = original.transcript.provenance
    source = original.source
    if source.role != "development" or asr.kind != "asr" or source.start_ms != 0:
        raise ValueError("expected the original development recording")
    path = BASE / "mugu-words.json"
    content = load(path)
    if content is None:
        if not allow_asr:
            raise ValueError("no word timing receipt")
        (audio,) = (
            f
            for f in Path("data/processed").glob("*/" + AUDIO)
            if not f.is_symlink() and digest(f) == asr.audio_sha256
        )
        if provenance(digest(audio), source.length_ms) != asr:
            raise ValueError("wrong development audio or ASR")
        raw = decode(audio, source.sha256, asr, source.length_ms)
        store(path, raw.model_dump_json())
    else:
        raw = Decode.model_validate_json(content)
    if raw.length_ms != source.length_ms or raw.baseline() != original.transcript:
        raise ValueError("word decode differs from original transcript")
    return raw


if __name__ == "__main__":
    os.umask(0o077)
    raw = lesson(allow_asr=True)
    print(
        f"Original Mugu transcript matched · {len(raw.baseline().utterances)} lines · "
        f"{sum(len(s.words) for s in raw.segments)} timed words · "
        f"{raw.elapsed_ms} ms ASR · {digest(BASE / 'mugu-words.json')}"
    )
