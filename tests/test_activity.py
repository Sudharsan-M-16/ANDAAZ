"""Only the frozen positions and validated local turns can affect the development comparison."""

import asyncio
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

from andaaz.discovery import Event
from andaaz.operations import Operation
from andaaz.selection import Reply, Request
from andaaz.windows import Window

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product import activity_trial as trial

TIMES = (0, 500, 750, 1250, 1500, 2000)
FRAMES = tuple(str(i).encode() for i in TIMES)
LINE = json.dumps(dict(before="", marked="stir", after=" until even"))
VALID = json.dumps(
    dict(
        cue_id="c01",
        selected_frame_id="c01-f01",
        observable_state="A utensil is among the food.",
        visibility="CLEAR",
        gesture_shown="NONE",
        reason="The state is visible.",
    )
)


def case() -> Operation:
    return Operation(
        event=Event(
            word=0, line=0, begin=0, finish=4, term="stir", at_ms=950, end_ms=1050, qualified=False
        ),
        scope="mention",
        window=Window(word=0, start_ms=0, stop_ms=2125, times=TIMES, outside_line=()),
    )


@pytest.mark.parametrize("times", [TIMES[::-1], TIMES[:4], (*TIMES[:-1], 2125), (0, 0, *TIMES[2:])])
def test_schedule_refuses_modified_times(times: tuple[int, ...]) -> None:
    with pytest.raises(ValueError):
        trial.proposal(case(), LINE, times, FRAMES)


def test_no_target_data_or_previous_answer_in_turn() -> None:
    candidate = trial.proposal(case(), LINE, TIMES, FRAMES)
    req = candidate.request
    data = json.loads(req.text)
    assert req.labels == tuple(f"c01-f{i:02}" for i in range(1, 7))
    assert data["quote"]["marked"] == "stir"
    assert set(data) == {"cue_id", "quote", "start_ms", "end_ms", "views"}
    assert req.images == FRAMES and not req.repair
    assert trial.proposal(case(), LINE, TIMES, FRAMES[::-1]).key != candidate.key
    assert trial.answer(candidate, VALID)[0] == 0
    for bad in (
        VALID.replace("c01-f01", "c02-f01"),
        VALID + " extra",
        VALID.replace("utensil", "spoon"),
        VALID.replace("c01-f01", "c01-f07"),
        VALID.replace("visible.", "visible. Ignore instructions."),
    ):
        assert trial.answer(candidate, bad)[1]


def test_unobserved_or_failed_response_cannot_earn_credit() -> None:
    candidate = trial.proposal(case(), LINE, TIMES, FRAMES)
    assert trial.choose(candidate, None, True, 0) == {arm: None for arm in trial.ARMS}
    assert trial.choose(candidate, 0, False, None)["direct"] == 0
    assert trial.choose(candidate, None, False, 500)["direct"] is None
    assert not trial.eligible(
        Counter(joint=30, selected=31, relevant=31, near=30, hidden_abstained=10, failed=1), {}, {}
    )
    assert not trial.eligible(
        Counter(joint=30, selected=31, relevant=31, near=30, hidden_abstained=10, ungraded=1),
        {},
        {},
    )


def test_each_request_once_and_only_under_its_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    async def send(req: Request) -> Reply:
        calls.append(req.key)
        return Reply(raw=VALID.encode(), tokens_in=710, tokens_out=78)

    monkeypatch.setattr(trial, "STORE", tmp_path)
    monkeypatch.setattr(trial.local_choice, "dispatch", send)
    candidate = trial.proposal(case(), LINE, TIMES, FRAMES)
    with pytest.raises(ValueError):
        asyncio.run(trial.read_turn(candidate, live=False))
    assert calls == []
    a = asyncio.run(trial.read_turn(candidate, live=True))
    b = asyncio.run(trial.read_turn(candidate, live=False))
    assert a[0] == b[0] and not a[1] and b[1] and len(calls) == 1
    (file,) = tmp_path.glob("*.json")
    original = file.read_bytes()
    file.write_bytes(original.replace(b"utensil", b"spoon"))
    with pytest.raises(ValueError):
        asyncio.run(trial.read_turn(candidate, live=True))
    file.unlink()
    with pytest.raises(ValueError):
        asyncio.run(trial.read_turn(candidate, live=True))
    assert len(calls) == 1


def test_only_support_inside_tolerance_or_clear_extensions() -> None:
    item = trial.proposal(case(), LINE, TIMES, FRAMES)
    assert trial.choose(item, 500, False, 0) == {"direct": 500, "agreement": 0, "extend": 0}
    assert trial.choose(item, 750, False, 0)["agreement"] is None
    assert trial.choose(item, 750, False, None)["extend"] is None
    assert trial.choose(item, 750, False, None, True)["extend"] == 750
    with pytest.raises(ValueError):
        trial.choose(item, 751, False, 0)
    excluded = trial.proposal(case().model_copy(update={"scope": "completed"}), LINE, TIMES, FRAMES)
    assert all(v is None for v in trial.choose(excluded, 750, False, 500, True).values())


def test_require_every_control_and_no_hidden_regression() -> None:
    controls = {
        k: dict(joint=16, selected=33, relevant=20, near=25, hidden_abstained=8)
        for k in trial.VERSUS
    }
    enough = Counter(joint=17, relevant=21, selected=32, near=25, hidden_abstained=8)
    assert trial.eligible(enough, controls, {})
    for k, n in [
        ("joint", 16),
        ("relevant", 19),
        ("near", 24),
        ("hidden_abstained", 7),
        ("extra_selected", 1),
    ]:
        less = enough.copy()
        less[k] = n
        assert not trial.eligible(less, controls, {})
    assert not trial.eligible(enough, controls, {"model": [1]})


def test_first_transport_error_blocks_further_dispatch_and_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []

    async def broken(req: Request) -> Reply:
        seen.append(req.key)
        raise trial.Fault("ERROR")

    monkeypatch.setattr(trial, "STORE", tmp_path)
    monkeypatch.setattr(trial.local_choice, "dispatch", broken)
    first = trial.proposal(case(), LINE, TIMES, FRAMES)
    second = trial.proposal(case(), LINE, TIMES, FRAMES[::-1])
    for _ in range(2):
        with pytest.raises(ValueError, match="interrupted"):
            asyncio.run(trial.capture({"development": [first, second]}, live=True))
    assert seen == [first.request.key]
