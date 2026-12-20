"""Local visual work. No cloud route, source text, media or credentials in this meter."""

import fcntl
import hashlib
import json
import os
import re
import stat
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal, Self
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from andaaz.alignment import unique_fields
from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Record
from andaaz.privacy import JOBS, private_directory
from andaaz.session import save_new

IST = timezone(timedelta(hours=5, minutes=30))
TOTAL = 25
DAILY = 5
NAME = "allowance.json"
MARKER = "initialized"
VERSION = b"local-visual-allowance-v1\n"
MAX_BYTES = 256000
type Outcome = Literal["OK", "INVALID", "THROTTLED", "DENIED", "TIMEOUT", "ERROR", "INTERRUPTED"]
type Finish = Literal["PAUSED", "READY", "FAILED"]
type Status = Literal["ACTIVE", "PAUSED", "UNKNOWN", "CANCELLED", "FAILED", "READY"]
type Cue = Annotated[int, Field(ge=1, le=12)]


class BudgetError(RuntimeError):
    """Never interpreted as a malformed model answer or retried by the selector."""


def identity(inputs: object) -> str:
    canonical = json.dumps(
        inputs, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False
    )
    return "j" + hashlib.sha256(canonical.encode()).hexdigest()[:32]


class Attempt(Record):
    cue: Cue
    slot: int = Field(ge=1, le=2)
    outcome: Outcome | None


class Entry(Record):
    key: Digest
    binding: Digest
    day: date
    revision: int = Field(ge=0)
    status: Status
    calls: tuple[Attempt, ...] = Field(max_length=24)

    @property
    def pending(self) -> bool:
        return bool(self.calls and self.calls[-1].outcome is None)

    @model_validator(mode="after")
    def valid(self) -> Self:
        seen: dict[int, Attempt] = {}
        for i, c in enumerate(self.calls):
            previous = seen.get(c.cue)
            if c.slot != (previous.slot + 1 if previous else 1) or (
                previous and previous.outcome not in ("INVALID", "THROTTLED")
            ):
                raise ValueError("attempt order")
            if c.outcome is None and (i != len(self.calls) - 1 or self.status != "ACTIVE"):
                raise ValueError("unsettled attempt")
            if c.outcome == "TIMEOUT" and (
                i != len(self.calls) - 1 or self.status not in ("UNKNOWN", "CANCELLED")
            ):
                raise ValueError("unresolved timeout")
            if c.outcome == "INTERRUPTED" and (
                i != len(self.calls) - 1 or self.status != "CANCELLED"
            ):
                raise ValueError("invalid interruption")
            seen[c.cue] = c
        if self.status == "UNKNOWN" and (not self.calls or self.calls[-1].outcome != "TIMEOUT"):
            raise ValueError("missing timeout")
        if self.revision < 2 * len(self.calls) - int(self.pending):
            raise ValueError("invalid revision")
        return self


class Account(Record):
    runs: tuple[Entry, ...] = Field(max_length=TOTAL)
    seal: Digest

    @model_validator(mode="after")
    def valid(self) -> Self:
        if (
            not self.runs
            or len({r.key for r in self.runs}) != len(self.runs)
            or sum(r.status in ("ACTIVE", "UNKNOWN") for r in self.runs) > 1
            or max(Counter(r.day for r in self.runs).values()) > DAILY
            or [r.day for r in self.runs] != sorted(r.day for r in self.runs)
            or self.seal != seal(self.runs)
        ):
            raise ValueError("damaged local allowance")
        return self


def seal(entries: tuple[Entry, ...]) -> str:
    return fingerprint(NAME, [entry.model_dump(mode="json") for entry in entries])


def _read(parent: int, name: str) -> bytes:
    with os.fdopen(
        os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent), "rb"
    ) as file:
        info = os.fstat(file.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_nlink != 1
            or info.st_mode & 0o077
            or not 0 < info.st_size <= MAX_BYTES
        ):
            raise ValueError("unsafe budget file")
        data = file.read(MAX_BYTES + 1)
        if len(data) != info.st_size:
            raise ValueError("changed budget file")
        return data


def _entries(parent: int) -> tuple[Entry, ...]:
    if os.fstat(parent).st_mode & 0o077:
        raise ValueError("allowance directory must be private")
    names = set(os.listdir(parent))
    if not names:
        return ()
    if names != {NAME, MARKER} or _read(parent, MARKER) != VERSION:
        raise ValueError("incomplete allowance")
    data = _read(parent, NAME)
    json.loads(data, object_pairs_hook=unique_fields)
    account = Account.model_validate_json(data)
    if account.model_dump_json().encode() != data:
        raise ValueError("noncanonical allowance")
    return account.runs


@dataclass(frozen=True)
class Allowance:
    folder: Path = JOBS / "allowance"

    def entries(self) -> tuple[Entry, ...]:
        try:
            with private_directory(self.folder) as parent:
                fcntl.flock(parent, fcntl.LOCK_SH | fcntl.LOCK_NB)
                return _entries(parent)
        except FileNotFoundError:
            if self.folder.exists() or self.folder.is_symlink():
                raise
            return ()

    def _change(
        self, key: str, change: Callable[[Entry | None, tuple[Entry, ...]], Entry]
    ) -> Entry:
        with private_directory(self.folder, create=True) as parent:
            fcntl.flock(parent, fcntl.LOCK_EX | fcntl.LOCK_NB)
            entries = _entries(parent)
            old = next((r for r in entries if r.key == key), None)
            updated = change(old, entries)
            if old == updated:
                return updated
            rows = (
                tuple(updated if r.key == key else r for r in entries)
                if old
                else (*entries, updated)
            )
            payload = Account(runs=rows, seal=seal(rows)).model_dump_json().encode()
            if len(payload) > MAX_BYTES:
                raise BudgetError("ALLOWANCE_FULL")
            if not entries:
                save_new(self.folder, MARKER, VERSION)
            temp = ".pending-" + uuid4().hex
            save_new(self.folder, temp, payload)
            os.replace(temp, NAME, src_dir_fd=parent, dst_dir_fd=parent)
            os.fsync(parent)
            return updated

    def begin(self, job: str, run: UUID, *, now: datetime | None = None) -> Entry:
        stamp = now or datetime.now(UTC)
        if not re.fullmatch(r"j[a-f0-9]{32}", job) or run.version != 4 or stamp.utcoffset() is None:
            raise ValueError("invalid local identity or clock")
        day = stamp.astimezone(IST).date()
        key = fingerprint("run", run.hex)
        binding = fingerprint("job", run.hex, job)

        def start(old: Entry | None, entries: tuple[Entry, ...]) -> Entry:
            if old and old.binding != binding:
                raise BudgetError("RUN_MISMATCH")
            if old and old.status != "PAUSED":
                return old
            if any(r.status in ("ACTIVE", "UNKNOWN") for r in entries):
                raise BudgetError("RUN_ACTIVE")
            if old:
                return old.model_copy(update={"status": "ACTIVE", "revision": old.revision + 1})
            if entries and day < entries[-1].day:
                raise BudgetError("CLOCK_ROLLBACK")
            if len(entries) >= TOTAL or sum(r.day == day for r in entries) >= DAILY:
                raise BudgetError("QUOTA_EXHAUSTED")
            return Entry(key=key, binding=binding, day=day, revision=0, status="ACTIVE", calls=())

        return self._change(key, start)

    def _update(self, expected: Entry, status: Status, calls: tuple[Attempt, ...]) -> Entry:
        def update(old: Entry | None, _entries: tuple[Entry, ...]) -> Entry:
            if expected != old:
                raise BudgetError("REVISION_CONFLICT")
            return Entry(
                key=expected.key,
                binding=expected.binding,
                day=expected.day,
                status=status,
                calls=calls,
                revision=expected.revision + 1,
            )

        return self._change(expected.key, update)

    def reserve(self, entry: Entry, cue: int) -> Entry:
        if entry.status != "ACTIVE" or entry.pending:
            raise BudgetError("RUN_NOT_AVAILABLE")
        previous = [c for c in entry.calls if c.cue == cue]
        if previous and (
            len(previous) >= 2 or previous[-1].outcome not in ("INVALID", "THROTTLED")
        ):
            raise BudgetError("ATTEMPT_EXHAUSTED")
        attempt = Attempt(cue=cue, slot=len(previous) + 1, outcome=None)
        return self._update(entry, "ACTIVE", (*entry.calls, attempt))

    def settle(self, entry: Entry, outcome: Outcome) -> Entry:
        if entry.status != "ACTIVE" or not entry.pending:
            raise BudgetError("NO_RESERVATION")
        current = entry.calls[-1]
        completed = Attempt(cue=current.cue, slot=current.slot, outcome=outcome)
        return self._update(
            entry, "UNKNOWN" if outcome == "TIMEOUT" else "ACTIVE", (*entry.calls[:-1], completed)
        )

    def finish(self, entry: Entry, status: Finish) -> Entry:
        if status not in ("PAUSED", "READY", "FAILED") or entry.status != "ACTIVE" or entry.pending:
            raise BudgetError("RUN_NOT_SETTLED")
        return self._update(entry, status, entry.calls)

    def cancel(self, entry: Entry, *, confirmed_idle: bool) -> Entry:
        if confirmed_idle is not True or entry.status not in ("UNKNOWN", "ACTIVE", "PAUSED"):
            raise BudgetError("CONFIRMATION_REQUIRED")
        calls = entry.calls
        if entry.pending:
            calls = (*calls[:-1], calls[-1].model_copy(update={"outcome": "INTERRUPTED"}))
        return self._update(entry, "CANCELLED", calls)
