"""Private owner annotations. Never change the archived evidence or public lessons."""

import fcntl
import hashlib
import os
import re
import stat
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, BinaryIO, Literal

from pydantic import Field, field_validator

from andaaz.contracts import Digest, Record, Spoken
from andaaz.evidence import MAX_CUES, Result
from andaaz.local import LocalLesson
from andaaz.session import private_directory

Note = Annotated[
    str,
    Field(min_length=1, max_length=160, pattern=r"^[^\p{C}\p{Zl}\p{Zp}\s][^\p{C}\p{Zl}\p{Zp}]*$"),
]
Unit = Literal[
    "cup", "tablespoon", "teaspoon", "spoon", "gram", "kg", "ml", "litre", "piece", "pinch"
]


class Measurement(Record):
    ingredient: str = Field(pattern=r"^[A-Za-z]+( [A-Za-z]+){0,4}$", max_length=64)
    value: str = Field(pattern=r"^([1-9][0-9]{0,5}(\.[0-9]{1,6})?|0\.[0-9]{1,6})$", max_length=13)
    unit: Unit

    @field_validator("value")
    @classmethod
    def positive(cls, value: str) -> str:
        if not value.strip("0."):
            raise ValueError("use a positive amount")
        return value


class Edit(Record):
    cue: int = Field(ge=1, le=MAX_CUES)
    expected_revision: int = Field(ge=0, lt=1000)
    request_id: str = Field(
        pattern=r"^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$"
    )
    reviewer: Note
    reason: Note
    amount: Measurement | None


class Change(Record):
    result_sha256: Digest
    source_sha256: Digest
    utterance_index: int = Field(ge=0, lt=200)
    edit: Edit
    revision: int = Field(ge=1, le=1000)
    previous: Digest | None
    created_at: str = Field(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")


class Entry(Change):
    checksum: Digest


class Decision(Record):
    cue: int = Field(ge=1, le=MAX_CUES)
    utterance_index: int = Field(ge=0, lt=200)
    revision: int = Field(ge=1, le=1000)
    checksum: Digest
    amount: Measurement | None


class ReviewSnapshot(Record):
    version: Literal["owner-view-v1"] = "owner-view-v1"
    result_sha256: Digest
    source_sha256: Digest
    revision: int = Field(ge=1, le=1000)
    decisions: tuple[Decision, ...] = Field(min_length=1, max_length=MAX_CUES)


def _hash(record: Record) -> str:
    return hashlib.sha256(record.model_dump_json().encode()).hexdigest()


class Journal:
    """One local, access-controlled JSON-lines file per canonical result."""

    def __init__(self, result: Result | LocalLesson, folder: Path) -> None:
        self.result = type(result).model_validate_json(result.model_dump_json())
        self.identity = _hash(self.result)
        self.path = folder / f"{self.identity}.jsonl"

    @contextmanager
    def _stream(self, *, write: bool) -> Generator[BinaryIO]:
        flags = os.O_RDWR | os.O_CREAT | os.O_APPEND if write else os.O_RDONLY
        with private_directory(self.path.parent, create=write) as home:
            fd = os.open(self.path.name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=home)
        with os.fdopen(fd, "a+b" if write else "rb") as file:
            details = os.fstat(fd)
            if (
                not stat.S_ISREG(details.st_mode)
                or details.st_nlink != 1
                or details.st_uid != os.getuid()
            ):
                raise ValueError("expected private file")
            fcntl.flock(fd, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            file.seek(0)
            yield file

    def _change(self, edit: Edit, entries: list[Entry], when: str) -> Change:
        if edit.expected_revision != len(entries):
            raise ValueError("stale revision")
        if edit.cue > len(self.result.moments):
            raise ValueError("unknown cue")
        cue = self.result.moments[edit.cue - 1]
        if any(
            isinstance(a, Spoken)
            and not re.search(r"\b(?:minutes?|hours?|seconds?)\b", a.quote, re.I)
            for a in cue.amounts
        ):
            raise ValueError("cue already contains a measure")
        line = self.result.transcript.utterances[cue.utterance_index]
        if edit.amount and not re.search(
            r"\b" + re.escape(edit.amount.ingredient) + r"\b", line.text, re.I
        ):
            raise ValueError("ingredient must be quoted in this cue")
        return Change(
            result_sha256=self.identity,
            source_sha256=self.result.source.sha256,
            utterance_index=cue.utterance_index,
            edit=edit,
            revision=len(entries) + 1,
            previous=entries[-1].checksum if entries else None,
            created_at=when,
        )

    def _read(self, file: BinaryIO) -> list[Entry]:
        entries: list[Entry] = []
        seen: set[str] = set()
        while raw := file.readline(8192):
            if not raw.endswith(b"\n"):
                raise ValueError("incomplete entry")
            item = Entry.model_validate_json(raw)
            expected = self._change(item.edit, entries, item.created_at)
            if (
                item.checksum != _hash(expected)
                or item.model_dump(exclude={"checksum"}) != expected.model_dump()
                or item.edit.request_id in seen
                or raw != item.model_dump_json().encode() + b"\n"
            ):
                raise ValueError("journal integrity check failed")
            seen.add(item.edit.request_id)
            entries.append(item)
        if os.fstat(file.fileno()).st_mode & 0o077:
            raise ValueError("expected owner-only file permissions")
        return entries

    def history(self) -> tuple[Entry, ...]:
        try:
            with self._stream(write=False) as file:
                return tuple(self._read(file))
        except FileNotFoundError:
            return ()

    def snapshot(self) -> ReviewSnapshot:
        """Export only the last checked decision per cue, bound to a private result."""
        if not isinstance(self.result, LocalLesson):
            raise ValueError("private lessons only")
        entries = self.history()
        if not entries:
            raise ValueError("no owner decisions")
        active = {e.edit.cue: e for e in entries}
        return ReviewSnapshot(
            source_sha256=self.result.source.sha256,
            result_sha256=self.identity,
            revision=len(entries),
            decisions=tuple(
                Decision(
                    cue=cue,
                    utterance_index=e.utterance_index,
                    revision=e.revision,
                    checksum=e.checksum,
                    amount=e.edit.amount,
                )
                for cue, e in sorted(active.items())
            ),
        )

    def apply(self, edit: Edit) -> Entry:
        edit = Edit.model_validate_json(edit.model_dump_json())
        with self._stream(write=True) as file:
            entries = self._read(file)
            for entry in entries:
                if entry.edit.request_id == edit.request_id:
                    if edit != entry.edit:
                        raise ValueError("request ID already used")
                    return entry
            change = self._change(edit, entries, datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
            item = Entry(**change.model_dump(), checksum=_hash(change))
            file.write(item.model_dump_json().encode() + b"\n")
            file.flush()
            os.fsync(file.fileno())
            return item

    def describe(self) -> str:
        entries = self.history()
        lines = [f"{self.result.source.dish} · private review · revision {len(entries)}"]
        for number, cue in enumerate(self.result.moments, 1):
            quote = self.result.transcript.utterances[cue.utterance_index]
            lines.append(
                f"{number} · {quote.start_ms} ms · {self.result.transcript.provenance.kind.upper()} · {quote.text!r}"
            )
            for entry in entries:
                if entry.edit.cue != number:
                    continue
                edit = entry.edit
                amount = edit.amount
                label = (
                    f"User-confirmed · {amount.ingredient} · {amount.value} {amount.unit}"
                    if amount
                    else "Left unknown"
                )
                lines.append(
                    f"  r{entry.revision} · record {entry.checksum[:12]} · {label} · {edit.reviewer} · {entry.created_at} · {edit.reason} · {edit.request_id}"
                )
        return "\n".join(lines)
