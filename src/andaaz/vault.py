"""Non-executable, path-free private playback archives with bounded decoding."""

import hashlib
import json
from collections.abc import Iterator
from typing import Literal, Self

from pydantic import Field, model_validator

from andaaz.alignment import unique_fields
from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Record
from andaaz.library import Shelf
from andaaz.local import Permit, check_partition

MAGIC = b"ANDAAZ-LIBRARY-1\n"
MAX_INDEX = 8_000_000
MAX_VIDEO = 100_000_000
MAX_TOTAL = 120_000_000
MAX_PACK = len(MAGIC) + 4 + MAX_INDEX + 8 * 4 + MAX_TOTAL


class Manifest(Record):
    version: Literal["playback-snapshot-1"] = "playback-snapshot-1"
    permissions: tuple[Digest, ...] = Field(min_length=1, max_length=8)
    selection: Digest
    shelf: Shelf

    @model_validator(mode="after")
    def complete(self) -> Self:
        if len(self.permissions) != len(self.shelf.chapters) or len(set(self.permissions)) != len(
            self.permissions
        ):
            raise ValueError("incomplete permission manifest")
        for c in self.shelf.chapters:
            check_partition(c.origin.source)
            check_partition(c.origin.proxy)
        return self

    def allows(self, permits: tuple[Permit, ...]) -> None:
        if self.permissions != tuple(fingerprint(p.model_dump()) for p in permits):
            raise ValueError("mismatched permission")
        for chapter, permit in zip(self.shelf.chapters, permits, strict=True):
            o = chapter.origin
            if (o.source, o.title, o.credit, o.offset_ms) != (
                permit.sha256,
                permit.dish,
                permit.credit,
                0,
            ):
                raise ValueError("unbound chapter")


def movies(shelf: Shelf, raw: Iterator[bytes]) -> Iterator[bytes]:
    remaining = MAX_TOTAL
    for ch, data in zip(shelf.chapters, raw, strict=True):
        if (
            not 0 < len(data) <= min(remaining, MAX_VIDEO)
            or hashlib.sha256(data).hexdigest() != ch.origin.proxy
        ):
            raise ValueError("media digest mismatch")
        remaining -= len(data)
        yield data


def encode(
    shelf: Shelf, permits: tuple[Permit, ...], raw: Iterator[bytes], selection: Digest
) -> Iterator[bytes]:
    manifest = Manifest(
        shelf=shelf,
        selection=selection,
        permissions=tuple(fingerprint(p.model_dump()) for p in permits),
    )
    manifest.allows(permits)
    packed = manifest.model_dump_json().encode()
    if len(packed) > MAX_INDEX:
        raise ValueError("oversize playback index")
    yield MAGIC
    yield len(packed).to_bytes(4)
    yield packed
    for data in movies(shelf, raw):
        yield len(data).to_bytes(4)
        yield data


def unpack(data: bytes, expected: Digest) -> tuple[Manifest, tuple[bytes, ...]]:
    if (
        len(data) > MAX_PACK
        or hashlib.sha256(data).hexdigest() != expected
        or not data.startswith(MAGIC)
    ):
        raise ValueError("untrusted snapshot")
    pos = len(MAGIC)

    def block(limit: int) -> bytes:
        nonlocal pos
        size = int.from_bytes(data[pos : pos + 4])
        pos += 4
        if not 0 < size <= limit or pos + size > len(data):
            raise ValueError("incomplete or oversized block")
        pos += size
        return data[pos - size : pos]

    payload = block(MAX_INDEX)
    json.loads(payload, object_pairs_hook=unique_fields)
    manifest = Manifest.model_validate_json(payload)
    if payload != manifest.model_dump_json().encode():
        raise ValueError("noncanonical playback index")
    clips = tuple(movies(manifest.shelf, (block(MAX_VIDEO) for _ in manifest.shelf.chapters)))
    if pos != len(data):
        raise ValueError("unexpected trailing data")
    return manifest, clips
