"""Recognize managed playback formats using bounded data reads. Never execute a reader."""

import base64
import json
import os
import re
import stat
from dataclasses import dataclass
from hashlib import sha256
from itertools import islice
from pathlib import Path

from pydantic import TypeAdapter

from andaaz.alignment import unique_fields
from andaaz.contracts import Digest
from andaaz.library import Shelf
from andaaz.local import LocalLesson
from andaaz.session import checked_bytes, private_directory
from andaaz.vault import MAX_INDEX, unpack

HTML_LIMIT = 180_000_000


@dataclass(frozen=True)
class File:
    path: Path
    device: int
    inode: int
    size: int
    changed_ns: int
    digest: str
    recordings: int = 1


def names(path: Path) -> tuple[str, ...]:
    try:
        with private_directory(path) as home, os.scandir(home) as entries:
            items = tuple(sorted(e.name for e in islice(entries, 513)))
    except FileNotFoundError:
        return ()
    if len(items) > 512:
        raise ValueError("excessive managed files")
    return items


def identity(path: Path, limit: int) -> tuple[File, bytes]:
    with private_directory(path.parent) as home:
        info = os.stat(path.name, dir_fd=home, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
            raise ValueError("expected unshared local file")
        data = checked_bytes(path, limit)
        after = os.stat(path.name, dir_fd=home, follow_symlinks=False)
        if (info.st_dev, info.st_ino, info.st_ctime_ns, info.st_size) != (
            after.st_dev,
            after.st_ino,
            after.st_ctime_ns,
            len(data),
        ):
            raise ValueError("changed file")
    return File(
        path, info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns, sha256(data).hexdigest()
    ), data


def _payload(data: bytes, opening: bytes, limit: int) -> bytes:
    if data.count(opening) != 1:
        raise ValueError("missing embedded content")
    begin = data.index(opening) + len(opening)
    end = data.index(b"</script>", begin)
    if not 0 < end - begin <= limit:
        raise ValueError("oversized content")
    return data[begin:end]


def _book(data: bytes) -> Shelf:
    raw = _payload(data, b'<script type="application/octet-stream" id="books">', 2 * MAX_INDEX)
    index = base64.b64decode(raw, validate=True)
    if (
        len(index) > MAX_INDEX
        or b'data-seal="' + sha256(index).hexdigest().encode() + b'"' not in data
    ):
        raise ValueError("unbound library")
    shelf = Shelf.model_validate_json(index)
    if shelf.model_dump_json().encode() != index:
        raise ValueError("noncanonical index")
    for i, chapter in enumerate(shelf.chapters):
        opening = f'<script type="application/octet-stream" id="film-{i}">'.encode()
        raw = _payload(data, opening, HTML_LIMIT)
        if _movie_hash(memoryview(raw)) != chapter.origin.proxy:
            raise ValueError("unbound playback source")
    return shelf


def _movie_hash(raw: memoryview) -> str:
    # Verify the actual payload in base64-aligned blocks without a movie-sized decode.
    if not 0 < len(raw) <= 133_333_336 or len(raw) % 4:
        raise ValueError("invalid embedded video size")
    value = sha256()
    chunk = 64 * 1024
    for start in range(0, len(raw), chunk):
        block = raw[start : start + chunk]
        if start + len(block) < len(raw) and block[-1] == ord("="):
            raise ValueError("early end of embedded video")
        value.update(base64.b64decode(block, validate=True))
    return value.hexdigest()


def _lesson(data: bytes) -> str:
    raw = _payload(data, b'<script id="payload" type="application/json">', HTML_LIMIT)
    # The private writer uses a flat JSON.stringify object with unescaped base64
    # values. Index its fields without materializing a second copy of that object.
    keys = re.compile(
        rb'"(index|result\.json|clip\.webm|words\.json|captions\.vtt|review\.json|frame-\d{1,8}\.jpg)":"'
    )
    fields: dict[str, memoryview] = {}
    if not raw.startswith(b"{") or not raw.endswith(b"}"):
        raise ValueError("unrecognized private viewer")
    at = 1
    while True:
        header = keys.match(raw, at)
        if header is None or len(fields) >= 100:
            raise ValueError("unrecognized private field")
        key = header[1].decode("ascii")
        if key in fields:
            raise ValueError("duplicate private field")
        end = raw.index(b'"', header.end())
        fields[key] = memoryview(raw)[header.end() : end]
        if end == len(raw) - 2:
            break
        if raw[end + 1] != ord(","):
            raise ValueError("invalid private field separator")
        at = end + 2
    if (
        not {"index", "clip.webm", "result.json"} <= fields.keys()
        or len(fields["index"]) >= 16384
        or len(fields["result.json"]) >= 2_000_000
    ):
        raise ValueError("incomplete or oversized private viewer")
    index = base64.b64decode(fields.pop("index"), validate=True)
    json.loads(index, object_pairs_hook=unique_fields)
    manifest = TypeAdapter(dict[str, Digest]).validate_json(index)
    if (
        b'data-seal="' + sha256(index).hexdigest().encode() + b'"' not in data
        or manifest.keys() != fields.keys()
    ):
        raise ValueError("unbound private index")
    result = base64.b64decode(fields["result.json"], validate=True)
    if manifest["result.json"] != sha256(result).hexdigest():
        raise ValueError("unbound private result")
    lesson = LocalLesson.model_validate_json(result)
    if (
        manifest["clip.webm"] != lesson.video_sha256
        or _movie_hash(fields["clip.webm"]) != lesson.video_sha256
    ):
        raise ValueError("unbound private video")
    return lesson.source.sha256


def recording_keys(file: File, data: bytes) -> tuple[str, ...]:
    name = file.path.name
    if name == f"lesson-{file.digest[:16]}.html":
        return (_lesson(data),)
    if name == f"library-{file.digest}.andaaz":
        manifest, _ = unpack(data, file.digest)
        shelf = manifest.shelf
    elif name == f"library-{file.digest}.html":
        shelf = _book(data)
    else:
        raise ValueError("wrong playback identity")
    return tuple(ch.origin.source for ch in shelf.chapters)


def working_files(path: Path, pattern: str) -> tuple[File, ...]:
    items = names(path)
    if not items or any(not re.fullmatch(pattern, n) for n in items):
        raise ValueError("unexpected contents in managed folder")
    return tuple(identity(path / n, 100_000_000)[0] for n in items)
