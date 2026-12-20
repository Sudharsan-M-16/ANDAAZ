"""Local development trials. A cache hit requires the original SDK receipt."""

import asyncio
import json
import os
import resource
from collections.abc import Sequence
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from typing import Self

from pydantic import Field, model_validator

from andaaz.alignment import parse_answer, select, unique_fields
from andaaz.cache import fingerprint, load
from andaaz.contracts import (
    Abstain,
    Digest,
    ProviderInfo,
    Record,
    Sample,
    Unavailable,
    Utterance,
    Visual,
)
from andaaz.evidence import MAX_CUES, Result, detect, sample_times
from andaaz.inputs import digest
from andaaz.media import VIDEO, decoded_times, frame_path, read_image, transcode
from andaaz.pipeline import SNAPSHOT
from andaaz.proof import check_turn, verify_provider
from andaaz.scoring import claims
from andaaz.strands_local import TEXT_SYSTEM, StrandsLocal, TextAnswer, Turn
from andaaz.study import Control, text_control

from .media import BASE, DEV, fixed, once
from .profile import recording


class Request(Record):
    line: Utterance
    times: tuple[int, int, int]

    @model_validator(mode="after")
    def valid_samples(self) -> Self:
        first, last = self.line.start_ms, self.line.end_ms
        a, b, c = self.times
        if not (1000 <= last - first <= 12000 and first <= a < b < c < last) or any(
            t % 125 for t in self.times
        ):
            raise ValueError("invalid sample request")
        return self


class Invocation(Record):
    key: Digest
    turns: tuple[Turn, ...] = Field(min_length=1, max_length=2)
    answer: Visual | Abstain | Unavailable | Control


class Pair(Record):
    index: int
    quote_sha256: Digest
    samples: tuple[Sample, ...] = Field(min_length=3, max_length=3)
    vision: Invocation
    text: Invocation
    cached_vision: bool
    cached_text: bool


class Batch(Record):
    source: Digest
    video: Digest
    provider: ProviderInfo
    requests_sha256: Digest
    pairs: tuple[Pair, ...] = Field(max_length=MAX_CUES)
    elapsed_ms: int
    cpu_ms: int
    peak_rss_kib: int
    metered_usd: int = Field(ge=0, le=0)


def provider_info() -> ProviderInfo:
    expected = Result.model_validate_json(SNAPSHOT.read_bytes()).provider
    verify_provider(expected)
    return expected


def sample(request: Request, folder: Path, source: str, grid: frozenset[int]) -> tuple[Sample, ...]:
    if not grid.issuperset(request.times):
        raise ValueError("sample missing from decoded grid")
    result: list[Sample] = []
    for label, at in zip(("A", "B", "C"), request.times, strict=True):
        path = frame_path(folder, at)
        if path.is_symlink():
            raise ValueError("linked image")
        with TemporaryDirectory(dir=folder) as scratch:
            fresh = Path(scratch) / "frame.jpg"
            transcode(
                folder / VIDEO,
                fresh,
                at,
                "-frames:v",
                "1",
                "-vf",
                "scale=480:270:flags=lanczos",
                "-q:v",
                "3",
            )
            read_image(fresh)
            if path.exists():
                if read_image(path) != read_image(fresh):
                    raise ValueError("stale candidate")
            else:
                fresh.rename(path)
        result.append(Sample(frame_id=label, source_sha256=source, at_ms=at, sha256=digest(path)))
    return tuple(result)


def identifier(
    info: ProviderInfo, source: str, line: Utterance, samples: tuple[Sample, ...]
) -> str:
    if samples:
        return fingerprint(info.model_dump(), line.model_dump(), [s.model_dump() for s in samples])
    return fingerprint(
        source, info.model_dump(), TEXT_SYSTEM, TextAnswer.model_json_schema(), line.model_dump()
    )


def validate(
    invocation: Invocation,
    info: ProviderInfo,
    source: str,
    line: Utterance,
    samples: tuple[Sample, ...],
    folder: Path,
) -> None:
    key = identifier(info, source, line, samples)
    if key != invocation.key or any(s.source_sha256 != source for s in samples):
        raise ValueError("invocation key mismatch")
    answer = invocation.answer
    if samples:
        if isinstance(answer, Control):
            raise ValueError("vision expected")
        if isinstance(answer, Unavailable):
            return
        raw = load(folder / f"vision-{key}.json")
        if raw is None or parse_answer(raw) != answer:
            raise ValueError("changed decision")
    else:
        if not isinstance(answer, Control) or len(invocation.turns) != 1:
            raise ValueError("expected one text control")
        if answer.status != "valid":
            return
        text = folder / f"text-{key}.json"
        if text.is_symlink() or text.stat().st_size > 1024:
            raise ValueError("unexpected control")
        raw = text.read_text()
        json.loads(raw, object_pairs_hook=unique_fields)
        if claims(line.text, TextAnswer.model_validate_json(raw).measures) != answer.measures:
            raise ValueError("changed text control")
    check_turn(invocation.turns[-1], line, samples, raw)


async def invoke(
    provider: StrandsLocal, source: str, line: Utterance, samples: tuple[Sample, ...], folder: Path
) -> tuple[Invocation, bool]:
    key = identifier(provider.info, source, line, samples)
    receipt = folder / f"turn-{key}.json"
    if receipt.is_symlink():
        raise ValueError("linked receipt")
    cached = receipt.exists()
    if cached:
        invocation = Invocation.model_validate_json(receipt.read_bytes())
    else:
        if any((folder / f"{prefix}-{key}.json").exists() for prefix in ("text", "vision")):
            raise ValueError("unverified cache")
        # Never silently replay an interrupted model call, including one that timed out.
        with (folder / f"reserved-{key}").open("x") as handle:
            handle.write(key)
        before = len(provider.turns)
        if samples:
            answer, actual, attempts = await select(provider, folder, line, samples)
            if actual != key or not 1 <= attempts <= 2 or len(provider.turns) - before != attempts:
                raise ValueError("unexpected call count")
        else:
            answer = await text_control(provider, line, folder / f"text-{key}.json")
        invocation = Invocation(key=key, turns=tuple(provider.turns[before:]), answer=answer)
        once(receipt, invocation.model_dump_json(indent=2) + "\n")
    validate(invocation, provider.info, source, line, samples, folder)
    return invocation, cached


def rc1_requests(name: str) -> tuple[Request, ...]:
    baseline = recording(name).baseline()
    requests: list[Request] = []
    for step in detect(baseline):
        line = baseline.utterances[step.utterance_index]
        a, b, c = sample_times(line, 0)
        requests.append(Request(line=line, times=(a[1], b[1], c[1])))
    return tuple(requests)


async def run(name: str, requests: Sequence[Request], provider: StrandsLocal) -> Batch:
    spec = fixed(name)
    if provider.info != provider_info() or len(requests) > MAX_CUES:
        raise ValueError("unapproved model or call count")
    before, cpu = perf_counter_ns(), process_time_ns()
    folder = BASE / name
    video = folder / VIDEO
    if video.is_symlink() or digest(video) != spec.identity.video:
        raise ValueError("changed proxy")
    grid = decoded_times(video, spec.identity.end - spec.identity.start)
    key = fingerprint(
        spec.identity.model_dump(), provider.info.model_dump(), [r.model_dump() for r in requests]
    )
    pairs: list[Pair] = []
    for i, r in enumerate(requests):
        samples = sample(r, folder, spec.identity.source, grid)
        vision, v_cached = await invoke(provider, spec.identity.source, r.line, samples, folder)
        text, t_cached = await invoke(provider, spec.identity.source, r.line, (), folder)
        pairs.append(
            Pair(
                index=i,
                quote_sha256=vision.turns[-1].quote_sha256,
                samples=samples,
                vision=vision,
                text=text,
                cached_vision=v_cached,
                cached_text=t_cached,
            )
        )
    result = Batch(
        source=spec.identity.source,
        video=spec.identity.video,
        provider=provider.info,
        requests_sha256=key,
        pairs=tuple(pairs),
        elapsed_ms=(perf_counter_ns() - before) // 1_000_000,
        cpu_ms=(process_time_ns() - cpu) // 1_000_000,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        metered_usd=0,
    )
    destination = folder / f"batch-{key}.json"
    if not destination.exists():
        once(destination, result.model_dump_json(indent=2) + "\n")
    else:
        previous = Batch.model_validate_json(destination.read_bytes())
        if [p.vision for p in previous.pairs] != [p.vision for p in pairs] or [
            p.text for p in previous.pairs
        ] != [p.text for p in pairs]:
            raise ValueError("saved execution differs from verified records")
    fresh = [
        turn
        for p in pairs
        for cached, record in [(p.cached_vision, p.vision), (p.cached_text, p.text)]
        if not cached
        for turn in record.turns
    ]
    print(
        f"{name} · {len(pairs)} pairs · {len(fresh)} new SDK turns · {sum(p.cached_vision for p in pairs)} vision and {sum(p.cached_text for p in pairs)} text hits · {sum(t.elapsed_ms for t in fresh)} ms in SDK · {result.elapsed_ms} ms elapsed · {digest(destination)}",
        flush=True,
    )
    return result


async def baseline() -> None:
    provider = StrandsLocal()
    print(provider.info.model_dump_json(), flush=True)
    for name in DEV:
        await run(name, rc1_requests(name), provider)


if __name__ == "__main__":
    os.umask(0o077)
    asyncio.run(baseline())
