"""Private process lock and atomic checkpoints. No network, transcript or media in status."""

import fcntl
import hashlib
import json
import os
import stat
from collections.abc import Generator
from contextlib import contextmanager
from itertools import islice
from pathlib import Path
from typing import Annotated, BinaryIO, Literal
from uuid import uuid4

from pydantic import Field, TypeAdapter

from andaaz.alignment import unique_fields
from andaaz.contracts import Digest, Moment, ProviderInfo, Record
from andaaz.evidence import MAX_CUES
from andaaz.local import LocalSource, Permit
from andaaz.privacy import private_directory as private_directory

STATE = "checkpoint.json"

type Milliseconds = Annotated[int, Field(ge=0)]


class StageTimes(Record):
    """Disjoint processing intervals. Time spent paused is deliberately absent."""

    media: Milliseconds
    speech: Milliseconds
    detection: Milliseconds = 0
    frames: Milliseconds = 0
    alignment: Milliseconds = 0
    validation: Milliseconds = 0
    assembly: Milliseconds | None = None


class Progress(Record):
    version: Literal["private-resume-v1"] = "private-resume-v1"
    source: LocalSource
    provider: ProviderInfo
    moments: tuple[Moment, ...] = Field(max_length=MAX_CUES)
    pending: bool
    hashes: dict[str, Digest] = Field(max_length=100)
    times: StageTimes | None = Field(default=None, exclude_if=lambda value: value is None)


class Prepared(Record):
    """A checked proxy or stopped speech screen. A pending turn cannot replay."""

    version: Literal["private-media-v1"]
    source: LocalSource
    provider: ProviderInfo
    pending: bool
    hashes: dict[str, Digest] = Field(max_length=5)
    media_ms: Milliseconds | None = Field(default=None, exclude_if=lambda value: value is None)


_WORK = TypeAdapter(Progress | Prepared)


def _regular(info: os.stat_result) -> None:
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
        raise ValueError("expected a regular private file")


@contextmanager
def lock_job(parent: Path) -> Generator[None]:
    with private_directory(parent) as home:
        flags = os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open(".lock", flags, 0o600, dir_fd=home)
        try:
            _regular(os.fstat(fd))
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            os.close(fd)


@contextmanager
def _read_file(home: int, name: str, limit: int) -> Generator[BinaryIO]:
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=home), "rb") as stream:
        info = os.fstat(stream.fileno())
        _regular(info)
        if info.st_size > limit:
            raise ValueError("excessive private file")
        yield stream


def checked_bytes(path: Path, limit: int) -> bytes:
    with private_directory(path.parent) as home, _read_file(home, path.name, limit) as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("excessive private file")
    return data


def checked_file(path: Path, limit: int = 1_000_000) -> bytes:
    data = checked_bytes(path, limit)
    json.loads(data, object_pairs_hook=unique_fields)
    return data


def inventory(folder: Path, *, completed: bool = False) -> dict[str, str]:
    result: dict[str, str] = {}
    skip = "integrity.json" if completed else STATE
    with private_directory(folder) as home, os.scandir(home) as entries:
        names = sorted(item.name for item in islice(entries, 101))
        if len(names) > 100:
            raise ValueError("excessive local assets")
        for name in names:
            with _read_file(home, name, 100_000_000) as stream:
                if name != skip:
                    expected = os.fstat(stream.fileno()).st_size
                    actual, sha = 0, hashlib.sha256()
                    while chunk := stream.read(262_144):
                        actual += len(chunk)
                        if actual > expected:
                            raise ValueError("private file grew during verification")
                        sha.update(chunk)
                    if actual != expected:
                        raise ValueError("truncated private file")
                    result[name] = sha.hexdigest()
    return result


def save_new(folder: Path, name: str, data: bytes) -> None:
    """Durable, exclusive writes. Incomplete records block recovery until reviewed."""
    if not name or Path(name).name != name or name in {".", ".."}:
        raise ValueError("invalid record name")
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
    with private_directory(folder) as home:
        with os.fdopen(os.open(name, flags, 0o600, dir_fd=home), "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.fsync(home)


def write_state(folder: Path, state: Prepared | Progress) -> None:
    with private_directory(folder) as home:
        try:
            current = os.stat(STATE, dir_fd=home, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            _regular(current)
        temp = ".checkpoint-" + uuid4().hex
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
        with os.fdopen(os.open(temp, flags, 0o600, dir_fd=home), "w") as f:
            f.write(state.model_dump_json())
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, STATE, src_dir_fd=home, dst_dir_fd=home)
        os.fsync(home)


def read_work(folder: Path, permit: Permit, *, completed: bool = False) -> Prepared | Progress:
    if folder.is_symlink():
        raise ValueError("unexpected job link")
    state = _WORK.validate_json(checked_file(folder / STATE))
    if state.pending:
        raise ValueError("unfinished job needs review")
    if Permit.model_validate_json(checked_file(folder / "permission.json", 16384)) != permit or (
        state.source.sha256,
        state.source.dish,
        state.source.credit,
    ) != (permit.sha256, permit.dish, permit.credit):
        raise ValueError("authorization has changed")
    actual = inventory(folder, completed=completed)
    if completed:
        if isinstance(state, Prepared) or "result.json" not in actual:
            raise ValueError("incomplete local job")
        actual.pop(STATE)
        actual.pop("result.json")
    if actual != state.hashes:
        raise ValueError("checkpoint content changed")
    return state


def read_state(folder: Path, permit: Permit, *, completed: bool = False) -> Progress:
    state = read_work(folder, permit, completed=completed)
    if isinstance(state, Prepared):
        raise ValueError("speech has not been prepared")
    return state
