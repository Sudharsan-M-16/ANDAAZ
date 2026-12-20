"""Bind local owner processing and individual selector calls to durable reservations."""

import asyncio
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import UUID

from andaaz.alignment import VisionProvider, parse_answer
from andaaz.allowance import Allowance, BudgetError, Entry, Finish, Outcome
from andaaz.contracts import ProviderInfo, Utterance


@dataclass
class Lease:
    ledger: Allowance
    current: Entry

    def reserve(self, cue: int) -> None:
        try:
            self.current = self.ledger.reserve(self.current, cue)
        except (ValueError, OSError) as error:
            raise BudgetError("RESERVATION_UNAVAILABLE") from error

    def settle(self, outcome: Outcome) -> None:
        try:
            self.current = self.ledger.settle(self.current, outcome)
        except (ValueError, OSError) as error:
            raise BudgetError("SETTLEMENT_UNAVAILABLE") from error

    def finish(self, status: Finish) -> None:
        self.current = self.ledger.finish(self.current, status)


@contextmanager
def processing(ledger: Allowance, job: str, run: UUID) -> Generator[Lease]:
    entry = ledger.begin(job, run)
    if entry.pending or entry.status != "ACTIVE":
        raise BudgetError("RUN_NOT_AVAILABLE")
    lease = Lease(ledger, entry)
    try:
        yield lease
    finally:
        # A lost reservation needs explicit reconciliation. Never clear it in cleanup.
        if lease.current.status == "ACTIVE" and not lease.current.pending:
            lease.finish("FAILED")


@dataclass(frozen=True)
class Guarded:
    """Reserve inside choose so the selector's repair also consumes its own slot."""

    provider: VisionProvider
    lease: Lease
    cue: int
    authorized: Callable[[], bool]

    @property
    def info(self) -> ProviderInfo:
        return self.provider.info

    async def choose(self, line: Utterance, images: tuple[bytes, ...]) -> str:
        try:
            if not self.authorized():
                raise BudgetError("CONSENT_CHANGED")
        except (OSError, ValueError) as error:
            raise BudgetError("CONSENT_CHANGED") from error
        self.lease.reserve(self.cue)
        try:
            raw = await self.provider.choose(line, images)
            parse_answer(raw)
        except (TimeoutError, asyncio.CancelledError):
            self.lease.settle("TIMEOUT")
            raise
        except (ValueError, RecursionError):
            self.lease.settle("INVALID")
            raise
        except OSError as error:
            self.lease.settle("DENIED" if isinstance(error, PermissionError) else "ERROR")
            raise
        self.lease.settle("OK")
        return raw
