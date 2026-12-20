"""Bounded visual candidate requests with no model-written prose in failure receipts."""

import asyncio
import hashlib
import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from time import perf_counter_ns
from typing import Literal

from pydantic import Field

from andaaz.alignment import TIMEOUT_SECONDS
from andaaz.allowance import BudgetError, Outcome
from andaaz.cache import fingerprint
from andaaz.claims import IntegrityError, inspect_answer
from andaaz.contracts import Digest, Record
from andaaz.frame_grid import selected
from andaaz.metered import Lease
from andaaz.v1 import CueCandidate, CueId
from andaaz.v1_cards import AlignmentResult, Violation
from andaaz.v1_run import Call, Count

type Failure = Literal["DENIED", "THROTTLED", "TIMEOUT", "ERROR"]
type Dispatch = Callable[["Request"], Awaitable["Reply"]]


class Fault(Exception):
    def __init__(self, code: Failure) -> None:
        super().__init__(code)
        self.code: Failure = code


@dataclass(frozen=True)
class Request:
    text: str
    labels: tuple[str, ...]
    images: tuple[bytes, ...]
    repair: Violation | None

    @property
    def key(self) -> str:
        return fingerprint(
            self.text,
            self.labels,
            [hashlib.sha256(i).hexdigest() for i in self.images],
            self.repair,
        )


class Reply(Record):
    raw: bytes = Field(max_length=4096)
    tokens_in: Count | None
    tokens_out: Count | None


class Observation(Record):
    call: Call
    request_sha256: Digest
    response_sha256: Digest | None
    violations: tuple[Violation, ...]


class Receipt(Record):
    cue_id: CueId
    turns: tuple[Observation, ...] = Field(min_length=1, max_length=2)
    reply: AlignmentResult | None


def make_request(
    cue: CueCandidate, images: Mapping[str, bytes], repair: Violation | None
) -> Request:
    state, labels = selected(cue)
    if state != "READY" or not labels:
        raise IntegrityError("ineligible cue")
    good = tuple(f for f in cue.candidate_frames if f.frame_id in labels)
    if set(images) != set(labels) or any(
        hashlib.sha256(images[f.frame_id]).hexdigest() != f.model_sha256
        or not cue.window_start_ms <= f.timestamp_ms < cue.window_end_ms
        for f in good
    ):
        raise IntegrityError("unbound visual input")
    text = json.dumps(
        dict(
            cue_id=cue.cue_id,
            category=cue.category,
            quote=cue.original_quote,
            start_ms=cue.start_ms,
            end_ms=cue.end_ms,
            views=[(f.frame_id, f.timestamp_ms) for f in good],
            repair=repair,
        ),
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    if len(text.encode()) > 4096:
        raise IntegrityError("oversized visual context")
    return Request(text, labels, tuple(images[k] for k in labels), repair)


def outcome(turn: Observation) -> Outcome:
    code = turn.call.error_code
    if turn.violations:
        if code != turn.violations[0]:
            raise IntegrityError("wrong failure code")
        return "INVALID"
    if code is None:
        return "OK"
    if code in ("DENIED", "THROTTLED", "TIMEOUT", "ERROR"):
        return code
    raise IntegrityError("unknown local failure")


def verify(cue: CueCandidate, images: Mapping[str, bytes], receipt: Receipt) -> None:
    if receipt.cue_id != cue.cue_id or not 1 <= len(receipt.turns) <= 2:
        raise IntegrityError("unexpected cue")
    previous: Observation | None = None
    for slot, turn in enumerate(receipt.turns, 1):
        repair = None
        if previous is not None:
            if previous.violations:
                repair = previous.violations[0]
            elif outcome(previous) != "THROTTLED":
                raise IntegrityError("unjustified attempt")
        code = outcome(turn)
        call = turn.call
        status = (
            ("REPAIR" if repair else "SUCCESS")
            if code == "OK"
            else "UNKNOWN_TIMEOUT"
            if code == "TIMEOUT"
            else "FAILED"
        )
        if (
            make_request(cue, images, repair).key != turn.request_sha256
            or call.slot != slot
            or call.cue_id != cue.cue_id
            or call.status != status
            or call.cost_reserved_microusd != 0
            or (code in ("OK", "INVALID")) != (turn.response_sha256 is not None)
        ):
            raise IntegrityError("unexpected attempt")
        previous = turn
    if receipt.reply is None:
        if receipt.turns[-1].call.error_code is None:
            raise IntegrityError("missing reply")
    else:
        raw = receipt.reply.model_dump_json().encode()
        if (
            receipt.turns[-1].call.error_code is not None
            or hashlib.sha256(raw).hexdigest() != receipt.turns[-1].response_sha256
            or inspect_answer(cue, raw) != (receipt.reply, ())
        ):
            raise IntegrityError("different selection")


async def align(
    cue: CueCandidate,
    images: Mapping[str, bytes],
    lease: Lease,
    dispatch: Dispatch,
    authorized: Callable[[], bool],
    *,
    delay: float = 1.0,
) -> Receipt:
    """Keep one durable slot for each local turn. Repair carries only the validation code."""
    turns: list[Observation] = []
    reply = None
    repair = None
    for slot in (1, 2):
        request = make_request(cue, images, repair)
        if not authorized():
            raise BudgetError("CONSENT_CHANGED")
        lease.reserve(cue.order)
        start = perf_counter_ns()
        errors: tuple[Violation, ...] = ()
        raw_hash = None
        code: Failure | Violation | None = None
        usage_in = usage_out = None
        try:
            async with asyncio.timeout(TIMEOUT_SECONDS):
                record = await dispatch(request)
            usage_in, usage_out = record.tokens_in, record.tokens_out
            reply, errors = inspect_answer(cue, record.raw)
            raw_hash = hashlib.sha256(
                reply.model_dump_json().encode() if reply else record.raw
            ).hexdigest()
            if errors:
                code = errors[0]
        except asyncio.CancelledError:
            lease.settle("TIMEOUT")
            raise
        except TimeoutError:
            code = "TIMEOUT"
        except Fault as error:
            code = error.code
        except OSError:
            code = "ERROR"
        ms = (perf_counter_ns() - start) // 1_000_000
        call = Call(
            cue_id=cue.cue_id,
            slot=slot,
            status=("REPAIR" if repair else "SUCCESS")
            if reply
            else "UNKNOWN_TIMEOUT"
            if code == "TIMEOUT"
            else "FAILED",
            input_tokens=usage_in,
            output_tokens=usage_out,
            latency_ms=ms,
            cost_reserved_microusd=0,
            error_code=code,
        )
        attempt = Observation(
            call=call, request_sha256=request.key, response_sha256=raw_hash, violations=errors
        )
        lease.settle(outcome(attempt))
        turns.append(attempt)
        if slot == 2 or (not errors and code != "THROTTLED"):
            break
        if code == "THROTTLED":
            await asyncio.sleep(delay)
        repair = errors[0] if errors else None
    result = Receipt(cue_id=cue.cue_id, turns=tuple(turns), reply=reply)
    verify(cue, images, result)
    return result
