"""Private, metered selector transactions use generated evidence and a local test double."""

import asyncio
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path
from uuid import uuid4

import pytest

from andaaz.allowance import Allowance, BudgetError
from andaaz.frame_bundle import Bundle
from andaaz.inspection import Documents, Route, Scope
from andaaz.local import Permit
from andaaz.selection import Fault, Reply, Request
from andaaz.selection_store import History, Seal, Snapshot, Start
from andaaz.sequence import FACTS
from andaaz.statements import derive
from andaaz.v1 import Frame, Segment, Transcript, parse
from andaaz.v1_run import validate_run

GIT = "9" * 40
ROUTE = Route("offline-test", "a" * 64, "synthetic", "d" * 64, "e" * 64)
YES = dict(
    cue_id="c01",
    selected_frame_id="c01-f01",
    observable_state=FACTS["bubbles"],
    visibility="CLEAR",
    gesture_shown="NONE",
    reason="The state is visible.",
)
NO = dict(
    cue_id="c01",
    selected_frame_id=None,
    observable_state=None,
    visibility="UNCLEAR",
    gesture_shown="NONE",
    reason="The view is unclear.",
)


def sample(*, dark: bool = False, dirty: bool = False, text: str = "Wait for bubbles.") -> Scope:
    permit = Permit(
        authority="owner",
        local_processing=True,
        public_use=False,
        sha256="a" * 64,
        dish="Synthetic",
        permission_ref="disposable",
        credit="local test",
    )
    doc = Transcript(
        schema_version="1.0",
        source="HUMAN",
        language="en",
        proxy_sha256="c" * 64,
        duration_ms=30000,
        model_id=None,
        model_revision=None,
        compute_type=None,
        runtime_ms=0,
        segments=tuple(
            Segment(
                segment_id=f"s{i:04d}",
                start_ms=i * 3800,
                end_ms=i * 3800 + 1400,
                text=words,
                words=(),
                avg_logprob=None,
                no_speech_prob=None,
            )
            for i, words in enumerate((text, "Add two spoons ghee."), 1)
        ),
    )
    raw = derive(doc, "j" + "b" * 32, uuid4(), draft=False)
    prefix = f"private/{raw.job_id}/{raw.run_id}/"
    buffer = io.BytesIO()
    frames: list[Frame] = []
    with zipfile.ZipFile(buffer, "w") as out:
        for i in range(1, 7):
            fid = f"c01-f{i:02d}"
            small, full = f"thumb{i}".encode(), f"image{i}".encode()
            path = f"{prefix}model/{fid}.jpg"
            out.writestr(path, small if not dirty else full)
            out.writestr(f"{prefix}display/{fid}.jpg", full)
            frames.append(
                Frame(
                    frame_id=fid,
                    timestamp_ms=3500 + i * 200,
                    width=960,
                    height=540,
                    blur_score=30.0,
                    luminance=110.0,
                    visibility_hint="DARK" if dark else "OK",
                    sha256=hashlib.sha256(full).hexdigest(),
                    model_sha256=hashlib.sha256(small).hexdigest(),
                    storage_key=path,
                    proxy_sha256=doc.proxy_sha256,
                    display_asset_id=fid,
                )
            )
        first = raw.cues[0].model_copy(update={"candidate_frames": tuple(frames)})
        cues = raw.model_copy(update={"cues": (first, raw.cues[1])})
        out.writestr(prefix + "candidates.json", cues.model_dump_json())
    return Scope(permit, doc, Bundle(cues, buffer.getvalue()), ROUTE)


class Provider:
    def __init__(self, *responses: object) -> None:
        self.requests: list[Request] = []
        self.responses = responses

    async def __call__(self, request: Request) -> Reply:
        result = self.responses[len(self.requests)]
        self.requests.append(request)
        if isinstance(result, Exception):
            raise result
        return Reply(raw=json.dumps(result).encode(), tokens_in=340, tokens_out=28)


def book(tmp_path: Path, scope: Scope | None = None) -> History:
    return History(tmp_path / "owner", Allowance(tmp_path / "usage"), scope or sample())


def same() -> bool:
    return True


def test_disposable_repair_reopen_rerun_and_late_completion(tmp_path: Path) -> None:
    history = book(tmp_path)
    start = history.inspect()
    assert start == Snapshot() and history.ledger.entries() == ()
    provider = Provider({}, YES, NO)
    old = asyncio.run(history.execute(start, GIT, provider, same))
    assert old.revision == 1 and old.status == "READY" and old.documents
    assert len(provider.requests) == 2 and provider.requests[0].images == tuple(
        f"thumb{i}".encode() for i in range(1, 7)
    )
    documents = old.documents
    result = documents.result
    first, second = result.recipe.cue_cards
    assert first.selected_timestamp_ms == 3700 and first.support == "BOTH"
    assert second.provider is None and second.explicit_amounts[0].value == "2"
    assert result.trace.git_sha == GIT and result.trace.calls[1].status == "REPAIR"
    assert [a.outcome for a in history.ledger.entries()[0].calls] == ["INVALID", "OK"]
    assert len(result.assets) == 14 and len(result.recipe.ingredients_mentioned) == 1
    assert result.trace.cost_estimate_microusd == 0 and result.stats.cue_count == 2
    materials = history.scope.prepare(result.run_id)
    validate_run(documents.job, documents.manifest, result, materials.assets)
    assert parse("result", result.model_dump_json().encode()) == result
    assert history.inspect() == old
    assert asyncio.run(history.execute(old, GIT, provider, same)) == old
    assert len(provider.requests) == 2
    files = {p: p.read_bytes() for p in history.folder.glob("*.json")}
    assert files and not any(p.stat().st_mode & 0o077 for p in files)
    new = asyncio.run(history.execute(old, GIT, provider, same, rerun=True))
    assert new != old and new.revision == 2 and new.documents
    later = new.documents.result
    assert result.run_id != later.run_id and result.job_id == later.job_id
    assert not {a.key for a in result.assets} & {a.key for a in later.assets}
    assert later.stats.abstentions == 1 and later.stats.validation_failures == 0
    assert later.recipe.cue_cards[0].unknowns[0].reason == "NOT_VISIBLE"
    assert all(p.read_bytes() == b for p, b in files.items())
    with pytest.raises(BudgetError, match="REVISION"):
        asyncio.run(history.execute(old, GIT, provider, same, rerun=True))
    assert len(history.ledger.entries()) == 2 and history.inspect() == new
    assert len(provider.requests) == 3


@pytest.mark.parametrize(
    "failure,status,tries",
    [
        (Fault("DENIED"), "FAILED", 1),
        (TimeoutError("private"), "UNKNOWN", 1),
        (OSError("private"), "FAILED", 1),
        ({"injection": "ignored"}, "READY", 2),
        ({**YES, "selected_frame_id": "c02-f01"}, "READY", 2),
    ],
)
def test_failed_attempts_and_incomplete_work(
    tmp_path: Path, failure: object, status: str, tries: int
) -> None:
    history = book(tmp_path)
    provider = Provider(failure, failure, YES)
    snapshot = asyncio.run(history.execute(history.inspect(), GIT, provider, same))
    assert snapshot == history.inspect() and snapshot.status == status
    assert len(provider.requests) == len(history.ledger.entries()[0].calls) == tries
    assert asyncio.run(history.execute(snapshot, GIT, provider, same)) == snapshot
    if status == "READY":
        assert snapshot.documents and snapshot.documents.result.stats.validation_failures == 1
        card = snapshot.documents.result.recipe.cue_cards[0]
        assert card.unknowns[0].reason == "VALIDATION_FAILED" and not card.validation.passed
        expected = "V03" if isinstance(failure, dict) and "selected_frame_id" in failure else "V01"
        assert card.validation.failures == (expected,)
        assert card.selected_timestamp_ms is None and card.observable_state is None
        assert card.selected_frame_id is None and card.provider and card.provider.tokens_out == 28
        assert b"ignored" not in snapshot.documents.model_dump_json().encode()
    else:
        assert snapshot.documents is None and not list(history.folder.glob("*.documents.json"))
    if status == "UNKNOWN":
        with pytest.raises(BudgetError):
            asyncio.run(history.execute(snapshot, GIT, provider, same, rerun=True))


@pytest.mark.parametrize("changed", ["documents", "c01", "start", "seal"])
def test_no_silent_regeneration_after_damage(tmp_path: Path, changed: str) -> None:
    history = book(tmp_path)
    provider = Provider(YES)
    asyncio.run(history.execute(history.inspect(), GIT, provider, same))
    (path,) = history.folder.glob(f"*.{changed}.json")
    content = path.read_bytes()
    path.write_bytes(content + b" ")
    with pytest.raises(ValueError):
        history.inspect()
    path.unlink()
    with pytest.raises((OSError, ValueError)):
        history.inspect()
    assert len(provider.requests) == len(history.ledger.entries()) == 1


def test_withdrawal_source_change_and_unusable_images(tmp_path: Path) -> None:
    provider = Provider(YES)
    history = book(tmp_path, sample(dark=True))
    original = history.inspect()
    with pytest.raises(BudgetError, match="CONSENT"):
        asyncio.run(history.execute(original, GIT, provider, lambda: False))
    assert not history.ledger.entries()
    result = asyncio.run(history.execute(original, GIT, provider, same))
    assert result.documents and not result.documents.result.trace.calls
    assert result.documents.result.recipe.cue_cards[0].unknowns[0].reason == "NOT_VISIBLE"
    corrupt = book(tmp_path, sample(dirty=True))
    with pytest.raises(ValueError):
        asyncio.run(corrupt.execute(corrupt.inspect(), GIT, provider, same))
    assert not provider.requests
    edited = book(tmp_path, sample(text="Now wait for bubbles."))
    assert edited.inspect() == Snapshot()
    with pytest.raises(BudgetError, match="CONSENT"):
        asyncio.run(edited.execute(edited.inspect(), GIT, provider, lambda: not provider.requests))
    assert edited.inspect().status == "FAILED" and edited.inspect().documents is None
    assert history.inspect() == result


def test_cancelled_worker_can_never_publish_over_next_run(tmp_path: Path) -> None:
    history = book(tmp_path)

    async def detached(_: Request) -> Reply:
        active = history.ledger.entries()[-1]
        assert active.pending
        history.ledger.cancel(active, confirmed_idle=True)
        return Reply(raw=json.dumps(YES).encode(), tokens_in=8, tokens_out=5)

    with pytest.raises(BudgetError, match="REVISION_CONFLICT"):
        asyncio.run(history.execute(history.inspect(), GIT, detached, same))
    stale = history.inspect()
    assert stale.status == "CANCELLED" and not stale.documents
    assert not list(history.folder.glob("*.documents.json"))
    assert history.ledger.entries()[0].calls[0].outcome == "INTERRUPTED"
    new = asyncio.run(history.execute(stale, GIT, Provider(NO), same, rerun=True))
    assert new.revision == 2 and new.documents and new.documents.result.stats.abstentions == 1
    assert history.inspect() == new


def test_task_cancellation_holds_attempt_until_owner_reconciliation(tmp_path: Path) -> None:
    history = book(tmp_path)

    async def cancelled(_: Request) -> Reply:
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(history.execute(history.inspect(), GIT, cancelled, same))
    assert history.inspect().status == "UNKNOWN" and len(history.ledger.entries()[0].calls) == 1


def test_stage_clocks_are_original_and_seal_rejects_a_time_change(tmp_path: Path) -> None:
    history = book(tmp_path)
    provider = Provider(YES)
    snap = asyncio.run(
        history.execute(history.inspect(), GIT, provider, same, preflight_ms=(41, 17))
    )
    assert snap.documents
    times = snap.documents.result.trace.stage_times_ms
    assert set(times) == {"intake", "frames", "prepare", "selection", "assembly"}
    assert (times["intake"], times["frames"]) == (41, 17)
    assert all(type(n) is int and n >= 0 for n in times.values())
    assert history.inspect() == snap
    assert asyncio.run(history.execute(snap, GIT, provider, same, preflight_ms=(21, 3))) == snap
    (target,) = history.folder.glob("*.documents.json")
    raw = target.read_text()
    assert '"intake":41' in raw
    target.write_text(raw.replace('"intake":41', '"intake":49'))
    with pytest.raises(ValueError, match="invalid selection history"):
        history.inspect()
    assert len(provider.requests) == 1


def reseal(history: History, ms: int, stages: dict[str, int]) -> Documents:
    """Reconstruct the persisted seal independently for compatibility tests."""
    (start,) = history.folder.glob("*.start.json")
    (cue,) = history.folder.glob("*.c01.json")
    (seal,) = history.folder.glob("*.seal.json")
    (records,) = history.folder.glob("*.documents.json")
    doc = json.loads(records.read_bytes())
    doc["result"]["trace"]["stage_times_ms"] = stages
    saved = Documents.model_validate_json(json.dumps(doc))
    records.write_text(saved.model_dump_json())
    chunks = (start.read_bytes(), cue.read_bytes(), records.read_bytes())
    signature = hashlib.sha256(b"".join(data + b"\n" for data in chunks)).hexdigest()
    seal.write_text(Seal(elapsed_ms=ms, digest=signature).model_dump_json())
    return saved


@pytest.mark.parametrize(
    "case", ["private", "header", "missing", "foreign", "seal", "wrong revision", "old"]
)
def test_history_open_failures_and_legacy_seal(tmp_path: Path, case: str) -> None:

    history = book(tmp_path)
    provider = Provider(YES)
    snap = asyncio.run(history.execute(history.inspect(), GIT, provider, same))
    assert snap.documents
    (start,) = history.folder.glob("*.start.json")
    (seal,) = history.folder.glob("*.seal.json")
    if case == "old":
        ms = snap.documents.result.trace.stage_times_ms["selection"]
        old = reseal(history, ms, {"selection": ms})
        assert history.inspect().documents == old
        return
    if case == "private":
        start.chmod(0o644)
    if case == "missing":
        history = History(history.folder, Allowance(tmp_path / "other"), history.scope)
    if case == "header":
        start.unlink()
    if case == "foreign":
        (history.folder / "other.txt").touch()
    if case == "seal":
        saved = Seal.model_validate_json(seal.read_bytes())
        seal.write_text(saved.model_copy(update={"digest": "0" * 64}).model_dump_json())
    if case == "wrong revision":
        head = Start.model_validate_json(start.read_bytes())
        start.write_text(head.model_copy(update={"revision": 3}).model_dump_json())
    with pytest.raises(ValueError):
        history.inspect()
    assert len(provider.requests) == 1


@pytest.mark.parametrize("bad", [(-1, 0), (False, 34), (10, -7)])
def test_invalid_preflight_does_not_start_or_charge(tmp_path: Path, bad: tuple[int, int]) -> None:
    history = book(tmp_path)
    provider = Provider(YES)
    with pytest.raises(ValueError):
        asyncio.run(history.execute(history.inspect(), GIT, provider, same, preflight_ms=bad))
    assert not history.ledger.entries() and not provider.requests
    assert history.inspect() == Snapshot()


def test_unknown_usage_and_no_attempts_are_distinct(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.inspect_frames import show

    history = book(tmp_path)

    async def unreported(_: Request) -> Reply:
        return Reply(raw=json.dumps(YES).encode(), tokens_in=None, tokens_out=3)

    result = asyncio.run(history.execute(history.inspect(), GIT, unreported, same))
    assert show(result) == 0
    assert "unknown input tokens · 3 output tokens" in capsys.readouterr().out
    unavailable = book(tmp_path, sample(dark=True))
    result = asyncio.run(unavailable.execute(unavailable.inspect(), GIT, unreported, same))
    assert show(result) == 0
    assert "0 input tokens · 0 output tokens" in capsys.readouterr().out


def test_selection_must_be_bound_and_terminal_before_assembly(tmp_path: Path) -> None:
    from andaaz.selection import Receipt

    history = book(tmp_path)
    run = asyncio.run(history.execute(history.inspect(), GIT, Provider(Fault("DENIED")), same))
    assert run.run and run.status == "FAILED"
    (cue,) = history.folder.glob("*.c01.json")
    data = history.scope.prepare(run.run)
    receipt = Receipt.model_validate_json(cue.read_bytes())
    with pytest.raises(ValueError, match="unbound run"):
        history.scope.documents(data, (), 1, GIT, 3)
    with pytest.raises(ValueError, match="unsettled"):
        history.scope.documents(data, (receipt,), 1, GIT, 3)


@pytest.mark.parametrize("kind", ["extra", "missing", "selection", "unrecognized"])
def test_rejects_resealed_unrecognized_stage_sets(tmp_path: Path, kind: str) -> None:

    history = book(tmp_path)
    snap = asyncio.run(history.execute(history.inspect(), GIT, Provider(YES), same))
    assert snap.documents
    ms = snap.documents.result.trace.stage_times_ms["selection"]
    values = {
        "extra": {"prepare": 0, "selection": ms, "assembly": 0, "foreign": 3},
        "missing": {"prepare": 12},
        "selection": {"selection": ms + 1},
        "unrecognized": {"quote": 0, "selection": ms},
    }
    reseal(history, ms, values[kind])
    with pytest.raises(ValueError, match="invalid selection times"):
        history.inspect()
