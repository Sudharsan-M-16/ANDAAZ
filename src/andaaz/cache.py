"""Small, bounded text caches for expensive local inference."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import Field

from andaaz.contracts import Digest, Record


def fingerprint(*parts: object) -> str:
    encoded = json.dumps(parts, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


class Entry(Record):
    checksum: Digest
    raw: str = Field(max_length=250_000)


def load(path: Path) -> str | None:
    if not path.exists():
        return None
    if path.is_symlink() or path.stat().st_size > 1_000_000:
        raise ValueError("unsafe cache entry")
    entry = Entry.model_validate_json(path.read_bytes())
    if entry.checksum != fingerprint(path.name, entry.raw):
        raise ValueError("cache checksum mismatch")
    return entry.raw


def store(path: Path, raw: str) -> None:
    entry = Entry(checksum=fingerprint(path.name, raw), raw=raw)
    with NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as temp:
        temp.write(entry.model_dump_json())
    Path(temp.name).replace(path)
