"""Per-source immutable local runs. The shared allowance is authoritative for settlement."""

import hashlib
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter_ns
from uuid import UUID, uuid4

from pydantic import UUID4, Field

from andaaz.allowance import Allowance, Attempt, BudgetError, Entry, Status
from andaaz.cache import fingerprint
from andaaz.claims import IntegrityError
from andaaz.contracts import Digest, Record
from andaaz.inspection import Documents, Materials, Scope
from andaaz.local import check_partition
from andaaz.metered import processing
from andaaz.privacy import JOBS, private_directory
from andaaz.retirement import names
from andaaz.selection import Dispatch, Receipt, align, outcome
from andaaz.session import checked_file, lock_job, save_new
from andaaz.v1 import LIMIT, JobId

HOME = JOBS / "selections"
FILES = r"(?:\.lock|j[0-9a-f]{32}-[0-9]{2}-[a-f0-9]{32}\.(?:start|documents|seal|c(?:0[1-9]|1[0-2]))\.json)"


class Start(Record):
    job: JobId
    run: UUID4
    previous: UUID4 | None
    revision: int = Field(ge=1, le=25)
    git_sha: str = Field(pattern=r"^[a-f0-9]{40}$")

    @property
    def prefix(self) -> str:
        return f"{self.job}-{self.revision:02d}-{self.run.hex}."


class Seal(Record):
    digest: Digest
    elapsed_ms: int = Field(ge=0)


@dataclass(frozen=True)
class Snapshot:
    revision: int = 0
    run: UUID | None = None
    status: Status | None = None
    documents: Documents | None = None


def _read[T: Record](file: Path, model: type[T]) -> T:
    raw = checked_file(file, LIMIT)
    item = model.model_validate_json(raw)
    if raw != item.model_dump_json().encode():
        raise IntegrityError("noncanonical stored selection")
    return item


def _seal(start: Start, receipts: tuple[Receipt, ...], docs: Documents, ms: int) -> Seal:
    digest = hashlib.sha256()
    for obj in (start, *receipts, docs):
        digest.update(obj.model_dump_json().encode() + b"\n")
    return Seal(digest=digest.hexdigest(), elapsed_ms=ms)


def _timed(docs: Documents, stages: dict[str, int]) -> Documents:
    """Keep the original wall clocks on replay. Earlier runs timed only selection."""
    trace = docs.result.trace
    core = ("prepare", "selection", "assembly")
    if (
        tuple(stages) not in (("selection",), core, ("intake", "frames", *core))
        or stages["selection"] != trace.stage_times_ms["selection"]
        or any(type(ms) is not int or ms < 0 for ms in stages.values())
    ):
        raise IntegrityError("invalid selection times")
    timed = trace.model_copy(update={"stage_times_ms": dict(stages)})
    result = docs.result.model_copy(update={"trace": timed})
    return docs.model_copy(update={"result": result})


@dataclass(frozen=True)
class History:
    folder: Path
    ledger: Allowance
    scope: Scope

    def _entry(self, start: Start) -> Entry:
        key = fingerprint("run", start.run.hex)
        for entry in self.ledger.entries():
            if entry.key == key and entry.binding == fingerprint("job", start.run.hex, start.job):
                return entry
        raise IntegrityError("unbound run history")

    def _verify(self, start: Start, entry: Entry, data: Materials) -> Documents:
        wanted = {"start", "documents", "seal"} | {c.cue_id for c in data.targets}
        if {start.prefix + n + ".json" for n in wanted} != {
            n for n in names(self.folder) if n.startswith(start.prefix)
        }:
            raise IntegrityError("incomplete or unexpected files")

        def path(name: str) -> Path:
            return self.folder / (start.prefix + name + ".json")

        receipts = tuple(_read(path(c.cue_id), Receipt) for c in data.targets)
        attempts = tuple(
            Attempt(cue=c.order, slot=t.call.slot, outcome=outcome(t))
            for c, r in zip(data.targets, receipts, strict=True)
            for t in r.turns
        )
        seal = _read(path("seal"), Seal)
        saved = _read(path("documents"), Documents)
        docs = self.scope.documents(data, receipts, start.revision, start.git_sha, seal.elapsed_ms)
        docs = _timed(docs, saved.result.trace.stage_times_ms)
        if (
            attempts != entry.calls
            or _read(path("start"), Start) != start
            or _seal(start, receipts, docs, seal.elapsed_ms) != seal
            or saved != docs
        ):
            raise IntegrityError("invalid selection history")
        return docs

    def inspect(self) -> Snapshot:
        """Read through the latest matching request. A failed rerun cannot revive its predecessor."""
        check_partition(self.scope.permit.sha256)
        check_partition(self.scope.speech.proxy_sha256)
        job = self.scope.job
        files = names(self.folder)
        if any(not re.fullmatch(FILES, n) for n in files):
            raise IntegrityError("foreign selection inventory")
        matching = [n for n in files if n.startswith(job + "-")]
        if not matching:
            return Snapshot()
        with private_directory(self.folder) as parent:
            if os.fstat(parent).st_mode & 0o077 or any(
                os.stat(n, dir_fd=parent, follow_symlinks=False).st_mode & 0o077 for n in matching
            ):
                raise IntegrityError("private history required")
        starts = [_read(self.folder / n, Start) for n in matching if n.endswith(".start.json")]
        previous = None
        prefixes: set[str] = set()
        for i, row in enumerate(starts, 1):
            if (
                row.job != job
                or row.revision != i
                or row.previous != previous
                or row.prefix + "start.json" not in matching
            ):
                raise IntegrityError("wrong run revision")
            prefixes.add(row.prefix)
            previous = row.run
        if not starts or any(n.split(".")[0] + "." not in prefixes for n in matching):
            raise IntegrityError("missing run header")
        latest = starts[-1]
        entry = self._entry(latest)
        docs = None
        if entry.status == "READY":
            docs = self._verify(latest, entry, self.scope.prepare(latest.run))
        return Snapshot(latest.revision, latest.run, entry.status, docs)

    async def execute(
        self,
        expected: Snapshot,
        git_sha: str,
        dispatch: Dispatch,
        authorized: Callable[[], bool],
        *,
        rerun: bool = False,
        preflight_ms: tuple[int, int] | None = None,
    ) -> Snapshot:
        if not authorized():
            raise BudgetError("CONSENT_CHANGED")
        with private_directory(self.folder, create=True) as parent, lock_job(self.folder):
            if os.fstat(parent).st_mode & 0o077:
                raise IntegrityError("private history required")
            current = self.inspect()
            if current != expected:
                raise BudgetError("REVISION_CONFLICT")
            if current.run is not None and not rerun:
                return current
            if current.status in ("UNKNOWN", "ACTIVE", "PAUSED"):
                raise BudgetError("RUN_NOT_AVAILABLE")
            if len(names(self.folder)) > 497:
                raise IntegrityError("selection inventory full")
            times: dict[str, int] = {}
            if preflight_ms is not None:
                intake, frames = preflight_ms
                if any(type(n) is not int or n < 0 for n in (intake, frames)):
                    raise IntegrityError("invalid preflight times")
                times.update(intake=intake, frames=frames)
            start = Start(
                job=self.scope.job,
                revision=current.revision + 1,
                run=uuid4(),
                previous=current.run,
                git_sha=git_sha,
            )
            before = perf_counter_ns()
            data = self.scope.prepare(start.run)
            times["prepare"] = (perf_counter_ns() - before) // 1_000_000

            def save(name: str, item: Record) -> None:
                raw = item.model_dump_json().encode()
                if len(raw) > LIMIT:
                    raise IntegrityError("oversized record")
                save_new(self.folder, start.prefix + name + ".json", raw)

            with processing(self.ledger, start.job, start.run) as lease:
                save("start", start)
                before = perf_counter_ns()
                receipts: list[Receipt] = []
                for c in data.targets:
                    receipt = await align(c, data.images(c), lease, dispatch, authorized)
                    save(c.cue_id, receipt)
                    receipts.append(receipt)
                    if outcome(receipt.turns[-1]) in ("TIMEOUT", "ERROR", "DENIED"):
                        if lease.current.status == "ACTIVE":
                            lease.finish("FAILED")
                        return self.inspect()
                ms = (perf_counter_ns() - before) // 1_000_000
                if not authorized():
                    raise BudgetError("CONSENT_CHANGED")
                times["selection"] = ms
                before = perf_counter_ns()
                docs = self.scope.documents(data, tuple(receipts), start.revision, git_sha, ms)
                times["assembly"] = (perf_counter_ns() - before) // 1_000_000
                docs = _timed(docs, times)
                save("documents", docs)
                save("seal", _seal(start, tuple(receipts), docs, ms))
                # Check durable bytes and source identity again before the compare-and-set.
                self._verify(start, self._entry(start), data)
                if not authorized() or self.inspect() != Snapshot(
                    start.revision, start.run, "ACTIVE"
                ):
                    raise BudgetError("CONSENT_OR_REVISION_CHANGED")
                lease.finish("READY")
            return self.inspect()
