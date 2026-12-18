"""Bounded visual selection. Provider output can never set a path or a timestamp."""

import asyncio
import hashlib
import json
from pathlib import Path
from typing import Protocol

from andaaz.cache import fingerprint, load, store
from andaaz.contracts import (
    Abstain,
    Decision,
    ProviderInfo,
    Sample,
    Unavailable,
    Utterance,
    Visual,
)
from andaaz.media import frame_path, read_image

MAX_RESPONSE_BYTES = 1024
TIMEOUT_SECONDS = 75
MAX_ATTEMPTS = 2


class VisionProvider(Protocol):
    @property
    def info(self) -> ProviderInfo: ...

    async def choose(self, line: Utterance, images: tuple[bytes, ...]) -> str: ...


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("ambiguous JSON fields")
    return data


def parse_answer(raw: object) -> Visual | Abstain:
    if not isinstance(raw, str):
        raise ValueError("expected JSON text")
    if len(raw.encode()) > MAX_RESPONSE_BYTES:
        raise ValueError("oversized response")
    return Decision.model_validate(json.loads(raw, object_pairs_hook=unique_fields)).choice


async def select(
    provider: VisionProvider,
    folder: Path,
    line: Utterance,
    samples: tuple[Sample, ...],
) -> tuple[Visual | Abstain | Unavailable, str, int]:
    if tuple(s.frame_id for s in samples) != ("A", "B", "C"):
        raise ValueError("expected ordered candidate set")
    images: list[bytes] = []
    for sample in samples:
        image = read_image(frame_path(folder, sample.at_ms))
        if (
            sample.source_sha256 != samples[0].source_sha256
            or not line.start_ms <= sample.at_ms < line.end_ms
            or sample.sha256 != hashlib.sha256(image).hexdigest()
        ):
            raise ValueError("candidate integrity failure")
        images.append(image)

    key = fingerprint(
        provider.info.model_dump(), line.model_dump(), [s.model_dump() for s in samples]
    )
    cache = folder / f"vision-{key}.json"
    cached = load(cache)
    if cached is not None:
        return parse_answer(cached), key, 0

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            async with asyncio.timeout(TIMEOUT_SECONDS):
                raw = await provider.choose(line, tuple(images))
            chosen = parse_answer(raw)
        except TimeoutError:
            return Unavailable(kind="unavailable", reason="timeout"), key, attempt
        except (ValueError, RecursionError):
            continue
        except OSError:
            return Unavailable(kind="unavailable", reason="provider_error"), key, attempt
        store(cache, raw)
        return chosen, key, attempt
    return Unavailable(kind="unavailable", reason="invalid_response"), key, MAX_ATTEMPTS
