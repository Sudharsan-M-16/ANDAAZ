"""Local human transcripts and replay positions. Preserve original clocks and attribution."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from andaaz.alignment import unique_fields
from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Millis, Record, Utterance
from andaaz.discovery import Clocks, indexed, validate
from andaaz.library import Chapter, Language, Origin, Replay, assemble
from andaaz.local import Permit
from andaaz.locate import Word
from andaaz.observations import Observation, Recommendation
from andaaz.review import Note
from andaaz.session import checked_file, lock_job, private_directory

MAX_RECORD = 2_000_000
MAX_CHANGES = 256
MAX_BYTES = 20_000_000


class Binding(Record):
    source: Digest
    proxy: Digest
    permission: Digest
    length_ms: int = Field(ge=30000, le=180000)
    audio: bool
    base: Digest | None

    @property
    def key(self) -> str:
        return fingerprint("editions-v1", self.model_dump())


class Passage(Record):
    line: Utterance
    words: tuple[Word, ...] = Field(default=(), max_length=500)


class Document(Record):
    operation: Literal["TRANSCRIPT", "NOTES"]
    language: Language
    paragraphs: tuple[Passage, ...] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def timing(self) -> Self:
        lines = tuple(row.line for row in self.paragraphs)
        clocks = tuple(row.words for row in self.paragraphs)
        validate(lines, clocks)
        for row in self.paragraphs:
            if any(ord(c) < 32 for c in row.line.text):
                raise ValueError("invalid transcript character")
            if row.words and (
                not indexed(row.line, row.words)
                or any(
                    not w.text.strip()
                    or not row.line.start_ms <= w.start_ms < w.end_ms <= row.line.end_ms
                    for w in row.words
                )
            ):
                raise ValueError("unbound supplied words")
        return self


class Position(Record):
    operation: Literal["REPLAY"]
    line: int = Field(ge=1, le=200)
    at_ms: Millis


class Withdraw(Record):
    operation: Literal["WITHDRAW"]
    revision: int = Field(ge=1, le=MAX_CHANGES)


class Edit(Record):
    binding: Digest
    expected_revision: int = Field(ge=0, lt=MAX_CHANGES)
    request_id: str = Field(
        pattern=r"^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$"
    )
    reason: Note
    action: Annotated[
        Document | Position | Observation | Withdraw, Field(discriminator="operation")
    ]


class Entry(Record):
    edit: Edit
    revision: int = Field(ge=1, le=MAX_CHANGES)
    previous: Digest
    recorded: str = Field(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
    digest: Digest

    @classmethod
    def signed(cls, edit: Edit, previous: str, when: str) -> Self:
        number = edit.expected_revision + 1
        return cls(
            edit=edit,
            revision=number,
            previous=previous,
            recorded=when,
            digest=fingerprint(edit.model_dump(), number, previous, when),
        )


def active(history: tuple[Entry, ...]) -> list[Entry]:
    stack: list[Entry] = []
    for row in history:
        command = row.edit.action
        if isinstance(command, Withdraw):
            if not stack or stack[-1].revision != command.revision:
                raise ValueError("withdraw the last active revision only")
            stack.pop()
        else:
            stack.append(row)
    return stack


def check(history: tuple[Entry, ...], binding: Binding, lines: int) -> None:
    stack: list[tuple[int, int]] = []
    ids: set[str] = set()
    previous = binding.key
    for i, entry in enumerate(history):
        edit = entry.edit
        if (
            edit.expected_revision != i
            or edit.binding != binding.key
            or edit.request_id in ids
            or entry != Entry.signed(edit, previous, entry.recorded)
        ):
            raise ValueError("broken revision or binding")
        ids.add(edit.request_id)
        previous = entry.digest
        action = edit.action
        if isinstance(action, Withdraw):
            if not stack or stack[-1][0] != action.revision:
                raise ValueError("withdraw the last active revision only")
            stack.pop()
        elif isinstance(action, Document):
            if action.operation == "TRANSCRIPT" and not binding.audio:
                raise ValueError("video without audio can only have owner notes")
            if action.paragraphs[-1].line.end_ms > binding.length_ms:
                raise ValueError("text outside video")
            stack.append((entry.revision, len(action.paragraphs)))
        else:
            size = stack[-1][1] if stack else lines
            times = (
                (action.at_ms,)
                if isinstance(action, Position)
                else tuple(f.at_ms for f in action.frames)
            )
            if action.line > size or any(t >= binding.length_ms or t % 125 for t in times):
                raise ValueError("invalid owner time or line")
            stack.append((entry.revision, size))


class Editions:
    """Atomically add numbered immutable entries. Readers and writers share a job lock."""

    def __init__(
        self,
        root: Path,
        binding: Binding,
        original_lines: int,
        *,
        source: tuple[Permit, Chapter | None] | None = None,
    ) -> None:
        if not 0 <= original_lines <= 200 or (binding.base is None) != (original_lines == 0):
            raise ValueError("missing base")
        self.folder = root / binding.key
        self.binding = binding
        self.original_lines = original_lines
        self.source = source

    def _read(self) -> tuple[Entry, ...]:
        with private_directory(self.folder) as home, os.scandir(home) as entries:
            names: set[str] = set()
            for entry in entries:
                if entry.name != ".lock":
                    names.add(entry.name)
                    if len(names) > MAX_CHANGES:
                        raise ValueError("too many edits")
        rows: list[Entry] = []
        size = 0
        for i, name in enumerate(sorted(names), 1):
            if name != f"{i:03d}.json":
                raise ValueError("interrupted or missing edition")
            payload = checked_file(self.folder / name, MAX_RECORD)
            size += len(payload)
            if size > MAX_BYTES:
                raise ValueError("excessive history")
            item = Entry.model_validate_json(payload)
            if (
                item.model_dump_json().encode() != payload
                or (self.folder / name).stat().st_mode & 0o077
            ):
                raise ValueError("noncanonical or exposed entry")
            rows.append(item)
        history = tuple(rows)
        check(history, self.binding, self.original_lines)
        return history

    def read(self) -> tuple[Entry, ...]:
        with private_directory(self.folder, create=True):
            pass
        with lock_job(self.folder):
            return self._read()

    def apply(self, raw: bytes) -> Entry:
        if len(raw) > MAX_RECORD:
            raise ValueError("edit too large")
        json.loads(raw, object_pairs_hook=unique_fields)
        edit = Edit.model_validate_json(raw)
        if edit.binding != self.binding.key:
            raise ValueError("wrong binding")
        with private_directory(self.folder, create=True) as home, lock_job(self.folder):
            history = self._read()
            for saved in history:
                if saved.edit.request_id == edit.request_id:
                    if saved.edit != edit:
                        raise ValueError("changed retry")
                    return saved
            if isinstance(edit.action, Observation):
                if self.source is None:
                    raise ValueError("missing source for owner observation")
                permit, base = self.source
                current = apply_editions(
                    permit,
                    self.binding,
                    base,
                    history,
                    tuple(range(0, self.binding.length_ms, 125)),
                )
                edit.action.verify(current.speech, current.navigation)
            now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            row = Entry.signed(edit, history[-1].digest if history else self.binding.key, now)
            check((*history, row), self.binding, self.original_lines)
            data = row.model_dump_json().encode()
            if (
                len(data) > MAX_RECORD
                or sum(len(x.model_dump_json().encode()) for x in history) + len(data) > MAX_BYTES
            ):
                raise ValueError("history limit reached")
            flags = os.O_CREAT | os.O_WRONLY | os.O_EXCL | os.O_NOFOLLOW
            temp = ".pending-" + edit.request_id
            with os.fdopen(os.open(temp, flags, 0o600, dir_fd=home), "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            # A hard link fails if the revision was already written. No previous entry changes.
            os.link(
                temp,
                f"{row.revision:03d}.json",
                src_dir_fd=home,
                dst_dir_fd=home,
                follow_symlinks=False,
            )
            os.unlink(temp, dir_fd=home)
            os.fsync(home)
            return row


def apply_editions(
    permit: Permit,
    binding: Binding,
    base: Chapter | None,
    entries: tuple[Entry, ...],
    ticks: tuple[int, ...],
) -> Chapter:
    if (
        permit.sha256 != binding.source
        or fingerprint(permit.model_dump()) != binding.permission
        or (base.speech if base else None) != binding.base
        or (
            base
            and (
                base.origin.source != binding.source
                or base.origin.proxy != binding.proxy
                or base.origin.length_ms != binding.length_ms
                or base.origin.title != permit.dish
                or base.origin.credit != permit.credit
            )
        )
        or ticks != tuple(range(0, binding.length_ms, 125))
    ):
        raise ValueError("wrong source")
    check(entries, binding, len(base.quotes) if base else 0)
    points: dict[int, Replay] = {}
    observations: dict[int, Recommendation] = {}
    doc: Entry | None = None
    for row in active(entries):
        change = row.edit.action
        if isinstance(change, Document):
            points.clear()
            observations.clear()
            doc = row
        elif isinstance(change, Observation):
            observations[change.word] = Recommendation.create(change, row.revision, row.digest)
        elif isinstance(change, Position):
            points[change.line] = Replay(
                line=change.line - 1, at_ms=change.at_ms, revision=row.revision, checksum=row.digest
            )
    if doc is not None and isinstance(doc.edit.action, Document):
        action = doc.edit.action
        source = Origin(
            title=permit.dish,
            credit=permit.credit,
            source=binding.source,
            proxy=binding.proxy,
            offset_ms=0,
            length_ms=binding.length_ms,
            kind="HUMAN" if action.operation == "TRANSCRIPT" else "NOTES",
            engine=None,
            revision=doc.digest,
            language=action.language,
        )
        clocks: Clocks = tuple(row.words for row in action.paragraphs)
        base = assemble(source, tuple(row.line for row in action.paragraphs), clocks, ticks)
    if base is None:
        raise ValueError("no timed transcript or notes")
    return Chapter.model_validate(
        base.model_dump()
        | {
            "replays": tuple(p.model_dump() for p in points.values()),
            "observations": tuple(r.model_dump() for r in observations.values()),
        }
    )
