"""Explicit local-only check. Permute genuine inputs while keeping the quote fixed."""

import asyncio

from andaaz.alignment import TIMEOUT_SECONDS, parse_answer
from andaaz.contracts import Visual
from andaaz.evidence import Result
from andaaz.inputs import development_source, digest
from andaaz.media import frame_path, read_image
from andaaz.pipeline import LESSON, SNAPSHOT
from andaaz.strands_local import StrandsLocal


async def check() -> None:
    result = Result.model_validate_json(SNAPSHOT.read_bytes())
    if result.source != development_source():
        raise ValueError("unexpected recording")
    provider = StrandsLocal()
    if provider.info != result.provider:
        raise ValueError("provider differs from the recorded run")
    print(provider.info.model_dump_json())
    moment = next(m for m in result.moments if m.cue == "hydrate")
    line = result.transcript.utterances[moment.utterance_index]
    print(line.model_dump_json())
    for order in (moment.candidates, moment.candidates[::-1]):
        paths = [frame_path(LESSON, sample.at_ms) for sample in order]
        if any(digest(p) != s.sha256 for p, s in zip(paths, order, strict=True)):
            raise ValueError("changed image")
        async with asyncio.timeout(TIMEOUT_SECONDS):
            raw = await provider.choose(line, tuple(read_image(p) for p in paths))
        choice = parse_answer(raw)
        print(f"A/B/C timestamps={[f.at_ms for f in order]} answer={choice.model_dump_json()}")
        if isinstance(choice, Visual):
            print("Selected source ms", order["ABC".index(choice.frame_id)].at_ms)


if __name__ == "__main__":
    asyncio.run(check())
