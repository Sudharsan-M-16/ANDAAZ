"""Local-only reservation and failure tests. Every file lives in a disposable directory."""

import asyncio
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier
from uuid import UUID, uuid1, uuid4

import pytest

from andaaz.alignment import select
from andaaz.allowance import Allowance, BudgetError, Entry, identity
from andaaz.contracts import ProviderInfo, Sample, Utterance
from andaaz.evidence import sample_times
from andaaz.inputs import digest
from andaaz.media import frame_path
from andaaz.metered import Guarded, processing

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts import local_budget

START = datetime(2026, 12, 19, 18, 29, 59, tzinfo=UTC)
JOB = identity({"pipeline": "synthetic", "label": "private display name", "source": "a" * 64})


def test_canonical_input_uuid_binding_zero_cost_and_repeat(tmp_path: Path) -> None:
    ledger = Allowance(tmp_path / "limit")
    assert (
        identity({"source": "a" * 64, "label": "private display name", "pipeline": "synthetic"})
        == JOB
    )
    assert (
        identity({"pipeline": "synthetic2", "label": "private display name", "source": "a" * 64})
        != JOB
    )
    assert JOB.startswith("j") and len(JOB) == 33
    with pytest.raises(ValueError):
        identity({"settings": float("nan")})
    with pytest.raises(ValueError):
        ledger.begin(JOB, uuid1(), now=START)
    with pytest.raises(ValueError):
        ledger.begin("not-a-job", uuid4(), now=START)
    with pytest.raises(ValueError):
        ledger.begin(JOB, uuid4(), now=START.replace(tzinfo=None))
    job = uuid4()
    ticket = ledger.begin(JOB, job, now=START)
    assert ticket == ledger.begin(JOB, job, now=START)
    with pytest.raises(BudgetError):
        ledger.begin(identity({"other": True}), job, now=START)
    complete = ledger.finish(ticket, "READY")
    assert ledger.begin(JOB, job, now=START) == complete
    with pytest.raises(BudgetError):
        ledger.reserve(ticket, 1)
    with pytest.raises(BudgetError):
        ledger.finish(complete, "FAILED")
    assert ledger.entries() == (complete,)
    fresh = ledger.begin(JOB, uuid4(), now=START)
    assert fresh.key != ticket.key and fresh.revision == 0
    with pytest.raises(BudgetError):
        ledger.finish(ticket, "READY")
    assert ledger.entries() == (complete, fresh)
    data = (tmp_path / "limit" / "allowance.json").read_text()
    for term in (JOB, job.hex, str(job), "private display name", "a" * 64):
        assert term not in data


def test_pending_timeout_and_both_slots_survive_restart(tmp_path: Path) -> None:
    ledger = Allowance(tmp_path / "limit")
    uid = uuid4()
    run = ledger.begin(JOB, uid, now=START)
    for bad in (0, 13, True):
        with pytest.raises(ValueError):
            ledger.reserve(run, bad)
    a = ledger.reserve(run, 12)
    assert a.pending and a.revision == 1 and a.calls[0].slot == 1
    restored = Allowance(ledger.folder)
    assert restored.entries() == (a,)
    with pytest.raises(BudgetError):
        restored.reserve(a, 12)
    with pytest.raises(BudgetError):
        restored.begin(JOB, uuid4(), now=START)
    with pytest.raises(BudgetError):
        restored.finish(a, "READY")
    after = restored.settle(a, "INVALID")
    b = restored.reserve(after, 12)
    assert b.calls[-1].slot == 2
    with pytest.raises(BudgetError):
        ledger.settle(a, "OK")
    unknown = restored.settle(b, "TIMEOUT")
    assert unknown.status == "UNKNOWN" and len(unknown.calls) == 2
    for held in (run, a, after, b, unknown):
        with pytest.raises(BudgetError):
            restored.reserve(held, 12)
    with pytest.raises(BudgetError):
        ledger.begin(JOB, uuid4(), now=START)
    with pytest.raises(BudgetError):
        ledger.finish(unknown, "READY")
    cancelled = ledger.cancel(unknown, confirmed_idle=True)
    assert cancelled.status == "CANCELLED" and len(cancelled.calls) == 2
    assert ledger.begin(JOB, uid, now=START) == cancelled
    with pytest.raises(BudgetError):
        ledger.reserve(cancelled, 1)
    assert ledger.begin(JOB, uuid4(), now=START).status == "ACTIVE"


def test_interrupted_slot_never_reissued_or_cleared_by_another_run(tmp_path: Path) -> None:
    ledger = Allowance(tmp_path / "limit")
    ticket = ledger.begin(JOB, uuid4(), now=START)
    pending = ledger.reserve(ticket, 1)
    with pytest.raises(BudgetError):
        ledger.cancel(pending, confirmed_idle=False)
    with pytest.raises(BudgetError):
        ledger.cancel(ticket, confirmed_idle=True)
    abandoned = ledger.cancel(pending, confirmed_idle=True)
    assert abandoned.calls[0].outcome == "INTERRUPTED"
    assert not abandoned.pending
    with pytest.raises(BudgetError):
        ledger.settle(pending, "OK")
    assert ledger.entries() == (abandoned,)


def test_pause_resume_keeps_count_and_credentials_cannot_trigger_retries(tmp_path: Path) -> None:
    ledger = Allowance(tmp_path / "limit")
    uid = uuid4()
    start = ledger.begin(JOB, uid, now=START)
    first = ledger.settle(ledger.reserve(start, 1), "THROTTLED")
    second = ledger.settle(ledger.reserve(first, 1), "INVALID")
    with pytest.raises(BudgetError):
        ledger.reserve(second, 1)
    paused = ledger.finish(second, "PAUSED")
    with pytest.raises(BudgetError):
        ledger.reserve(paused, 2)
    new = ledger.begin(JOB, uuid4(), now=START)
    with pytest.raises(BudgetError):
        ledger.begin(JOB, uid, now=START)
    ledger.finish(new, "FAILED")
    resumed = ledger.begin(JOB, uid, now=START + timedelta(days=1))
    assert resumed.calls == second.calls and resumed.revision > paused.revision
    with pytest.raises(BudgetError):
        ledger.reserve(resumed, 1)
    for j, code in enumerate(("OK", "DENIED", "ERROR"), 2):
        resumed = ledger.settle(ledger.reserve(resumed, j), code)
        with pytest.raises(BudgetError):
            ledger.reserve(resumed, j)
    assert len(ledger.entries()) == 2


def test_limits_at_india_midnight_and_clock_rollback(tmp_path: Path) -> None:
    ledger = Allowance(tmp_path / "limit")
    today = START
    for day in range(5):
        for i in range(5):
            entry = ledger.begin(JOB, uuid4(), now=today)
            assert entry.day.isoformat() == f"2026-12-{19 + day}"
            ledger.finish(entry, "READY" if i else "FAILED")
        with pytest.raises(BudgetError):
            ledger.begin(JOB, uuid4(), now=today)
        today += timedelta(seconds=1) if day == 0 else timedelta(days=1)
        if day == 1:
            with pytest.raises(BudgetError):
                ledger.begin(JOB, uuid4(), now=START - timedelta(days=2))
    with pytest.raises(BudgetError):
        ledger.begin(JOB, uuid4(), now=today)
    assert len(ledger.entries()) == 25


def test_competing_run_and_slot_reservations(tmp_path: Path) -> None:
    gate = Barrier(6)
    ledger = Allowance(tmp_path / "limit")

    def attempt(run: Entry | None) -> Entry | None:
        gate.wait(timeout=5)
        try:
            return ledger.reserve(run, 1) if run else ledger.begin(JOB, uuid4(), now=START)
        except (BudgetError, BlockingIOError):
            return None

    with ThreadPoolExecutor(max_workers=6) as pool:
        starts = [s for s in pool.map(attempt, [None] * 6) if s]
        assert len(starts) == 1
        slots = [s for s in pool.map(attempt, [starts[0]] * 6) if s]
    assert len(slots) == 1 and ledger.entries() == tuple(slots)


@pytest.mark.parametrize(
    "damage", ["missing", "extra", "link", "truncated", "tamper", "shared", "hard", "directory"]
)
def test_inconsistent_allowance_never_resets(tmp_path: Path, damage: str) -> None:
    folder = tmp_path / "limit"
    ledger = Allowance(folder)
    ledger.begin(JOB, uuid4(), now=START)
    path = folder / "allowance.json"
    if damage == "missing":
        path.unlink()
    elif damage == "extra":
        (folder / "pending.tmp").write_text("")
    elif damage == "link":
        path.rename(tmp_path / "copy")
        path.symlink_to(tmp_path / "copy")
    elif damage == "truncated":
        path.write_bytes(b"{")
    elif damage == "tamper":
        path.write_bytes(path.read_bytes().replace(b"ACTIVE", b"PAUSED"))
    elif damage == "shared":
        path.chmod(0o644)
    elif damage == "hard":
        os.link(path, tmp_path / "copy")
    elif damage == "directory":
        folder.chmod(0o755)
    with pytest.raises((BudgetError, ValueError, OSError)):
        ledger.begin(JOB, UUID(int=42, version=4), now=START)


def test_legacy_selector_debits_before_dispatch_and_cannot_repeat_invalid_turns(
    tmp_path: Path,
) -> None:
    ledger = Allowance(tmp_path / "limit")
    ident = uuid4()

    class Check:
        info = ProviderInfo(
            route="test",
            model="bounded",
            digest="1" * 64,
            prompt_version="1",
            config_sha256="2" * 64,
        )
        calls = 0

        async def choose(self, line: Utterance, images: tuple[bytes, ...]) -> str:
            self.calls += 1
            current = Allowance(ledger.folder).entries()[0]
            assert current.pending and current.calls[-1].slot == self.calls
            assert current.calls[-1].cue == 4
            return '{"choice":{"kind":"abstain","reason":"unclear"}}' if self.calls == 2 else "{}"

    source = Check()
    line = Utterance(start_ms=0, end_ms=1000, text="Stir.")
    vals: list[Sample] = []
    for name, at in sample_times(line, 0):
        f = frame_path(tmp_path, at)
        f.write_bytes(b"\xff\xd8" + name.encode() + b"\xff\xd9")
        vals.append(Sample(frame_id=name, at_ms=at, sha256=digest(f), source_sha256="2" * 64))
    with processing(ledger, JOB, ident) as lease:
        provider = Guarded(source, lease, 4, lambda: True)
        choice, key, attempts = asyncio.run(select(provider, tmp_path, line, tuple(vals)))
        assert attempts == 2 and choice.kind == "abstain"
        assert [c.outcome for c in lease.current.calls] == ["INVALID", "OK"]
        assert asyncio.run(select(provider, tmp_path, line, tuple(vals)))[2] == 0
        (tmp_path / f"vision-{key}.json").unlink()
        with pytest.raises(BudgetError):
            asyncio.run(select(provider, tmp_path, line, tuple(vals)))
        assert source.calls == 2
        lease.finish("READY")
    with pytest.raises(BudgetError), processing(ledger, JOB, ident):
        pytest.fail("terminal run reissued")


@pytest.mark.parametrize(
    ("error", "outcome"),
    [
        (TimeoutError(), "TIMEOUT"),
        (asyncio.CancelledError(), "TIMEOUT"),
        (PermissionError(), "DENIED"),
        (OSError(), "ERROR"),
        (ValueError(), "INVALID"),
    ],
)
def test_guard_preserves_provider_failure(
    tmp_path: Path, error: BaseException, outcome: str
) -> None:
    ledger = Allowance(tmp_path / "limit")

    class Broken:
        info = ProviderInfo(
            route="test",
            model="bounded",
            digest="1" * 64,
            prompt_version="1",
            config_sha256="2" * 64,
        )

        async def choose(self, line: Utterance, images: tuple[bytes, ...]) -> str:
            raise error

    line = Utterance(start_ms=0, end_ms=1000, text="Stir.")
    with pytest.raises(type(error)), processing(ledger, JOB, uuid4()) as lease:
        asyncio.run(Guarded(Broken(), lease, 1, lambda: True).choose(line, ()))
    entry = ledger.entries()[0]
    assert entry.status == ("UNKNOWN" if outcome == "TIMEOUT" else "FAILED")
    assert len(entry.calls) == 1 and entry.calls[0].outcome == outcome


def test_permission_revoked_before_dispatch(tmp_path: Path) -> None:
    class Blocked:
        info = ProviderInfo(
            route="test",
            model="bounded",
            digest="1" * 64,
            prompt_version="1",
            config_sha256="2" * 64,
        )

        async def choose(self, line: Utterance, images: tuple[bytes, ...]) -> str:
            pytest.fail("revoked input dispatched")

    ledger = Allowance(tmp_path / "limit")
    with pytest.raises(BudgetError), processing(ledger, JOB, uuid4()) as lease:
        guard = Guarded(Blocked(), lease, 1, lambda: False)
        asyncio.run(guard.choose(Utterance(start_ms=0, end_ms=1000, text="Stir."), ()))
    entry = ledger.entries()[0]
    assert entry.status == "FAILED" and not entry.calls


def test_owner_preview_and_explicit_idle_confirmation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    ledger = Allowance()
    assert local_budget.show(False) == 0
    assert not ledger.folder.exists()
    uid = uuid4()
    started = ledger.begin(JOB, uid)
    ticket = ledger.reserve(started, 3)
    meter = ledger.folder / "allowance.json"
    before = meter.read_bytes()
    assert local_budget.show(False) == 0
    log = capsys.readouterr().out
    assert "1/5" in log and "1/25" in log and "reserved" in log
    assert JOB not in log and ticket.key not in log and str(uid) not in log

    def refuse(_prompt: str) -> str:
        return "yes"

    monkeypatch.setattr("builtins.input", refuse)
    assert local_budget.show(True) == 4
    assert meter.read_bytes() == before

    def confirm(prompt: str) -> str:
        assert local_budget.challenge(ticket) in prompt
        return local_budget.challenge(ticket)

    monkeypatch.setattr("builtins.input", confirm)
    assert local_budget.show(True) == 0
    assert ledger.entries()[0].status == "CANCELLED"
    assert local_budget.show(True) == 4
    assert len(ledger.entries()) == 1


def test_power_loss_at_atomic_replace_quarantines_debris(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = Allowance(tmp_path / "limit")
    ticket = ledger.begin(JOB, uuid4())
    data = (ledger.folder / "allowance.json").read_bytes()

    def fail(*args: object, **kw: object) -> None:
        raise OSError("interrupted")

    with monkeypatch.context() as m:
        m.setattr(os, "replace", fail)
        with pytest.raises(OSError, match="interrupted"):
            ledger.reserve(ticket, 1)
    assert data == (ledger.folder / "allowance.json").read_bytes()
    with pytest.raises(ValueError, match="incomplete"):
        ledger.reserve(ticket, 1)


def test_same_run_while_pending_never_gets_another_call(tmp_path: Path) -> None:
    ledger = Allowance(tmp_path / "limit")
    uid = uuid4()
    with processing(ledger, JOB, uid) as lease:
        lease.reserve(1)
    with pytest.raises(BudgetError), processing(ledger, JOB, uid):
        pytest.fail("resumed pending call")
    assert ledger.entries()[0].pending


@pytest.mark.parametrize(
    ("attempts", "status", "revision", "message"),
    [
        (((1, 1, "INVALID"), (1, 2, "INVALID"), (1, 2, "OK")), "ACTIVE", 6, "attempt order"),
        (
            ((1, 1, "THROTTLED"), (1, 2, "THROTTLED"), (2, 1, "OK"), (1, 2, "OK")),
            "ACTIVE",
            8,
            "attempt order",
        ),
        (((2, 2, "OK"),), "ACTIVE", 2, "attempt order"),
        (((2, 1, "OK"), (2, 2, "OK")), "ACTIVE", 4, "attempt order"),
        (((1, 1, None), (2, 1, "OK")), "ACTIVE", 4, "unsettled attempt"),
        (((1, 1, None),), "READY", 2, "unsettled attempt"),
        (((1, 1, "TIMEOUT"),), "READY", 2, "unresolved timeout"),
        (((1, 1, "TIMEOUT"), (2, 1, "OK")), "UNKNOWN", 4, "unresolved timeout"),
        (((1, 1, "INTERRUPTED"),), "ACTIVE", 2, "invalid interruption"),
        ((), "UNKNOWN", 2, "missing timeout"),
        (((1, 1, "OK"),), "ACTIVE", 1, "invalid revision"),
    ],
)
def test_reject_impossible_persisted_attempts(
    attempts: tuple[tuple[int, int, str | None], ...], status: str, revision: int, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        Entry.model_validate(
            dict(
                key="1" * 64,
                binding="2" * 64,
                day=START.date(),
                status=status,
                revision=revision,
                calls=tuple(dict(cue=c, slot=s, outcome=o) for c, s, o in attempts),
            )
        )


def test_noncanonical_and_excessive_budget_fails_without_replacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from andaaz import allowance

    ledger = Allowance(tmp_path / "limit")
    entry = ledger.begin(JOB, uuid4(), now=START)
    current = ledger.folder / allowance.NAME
    saved = current.read_bytes()
    with pytest.raises(BudgetError, match="NO_RESERVATION"):
        ledger.settle(entry, "OK")
    monkeypatch.setattr(allowance, "MAX_BYTES", len(saved))
    with pytest.raises(BudgetError, match="ALLOWANCE_FULL"):
        ledger.reserve(entry, 1)
    assert current.read_bytes() == saved
    monkeypatch.setattr(allowance, "MAX_BYTES", len(saved) + 1)
    current.write_bytes(saved + b"\n")
    with pytest.raises(ValueError, match="noncanonical"):
        ledger.entries()


def test_missing_allowance_record_is_not_a_fresh_account(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import Mock

    from andaaz import allowance

    ledger = Allowance(tmp_path / "budget")
    ledger.begin(JOB, uuid4(), now=START)
    # Simulate a preexisting account that loses its record between list and open.
    monkeypatch.setattr(allowance, "_read", Mock(side_effect=FileNotFoundError))
    with pytest.raises(FileNotFoundError):
        ledger.entries()
