"""The research picker sees only visible evidence, action name and word time."""

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

from andaaz.discovery import Event
from andaaz.operations import Operation
from andaaz.sequence import Pick
from andaaz.windows import Window

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.visibility_policy import DECLINE, POLICIES, Ratings, parse, select
    from scripts.product.visibility_trial import eligible
    from scripts.product.vision import MODEL, interpret, key_for


def example(term: str = "stir") -> Operation:
    event = Event(
        word=0, line=0, begin=0, finish=len(term), term=term, at_ms=220, end_ms=280, qualified=False
    )
    window = Window(
        word=0, start_ms=0, stop_ms=650, times=(0, 100, 200, 300, 400, 500), outside_line=()
    )
    return Operation(event=event, scope="mention", window=window)


VOTES = Ratings(A1="missing", A2="missing", B1="direct", B2="direct", C1="missing", C2="clue")
OLD = Pick(cell="B2", feature="tool")


@pytest.mark.parametrize(
    "bad",
    [
        "{}",
        "[]",
        "",
        "x" * 1025,
        '{"A1":"direct","A1":"clue"}',
        VOTES.model_dump_json() + " extra",
        VOTES.model_dump_json().replace("clue", "1"),
        VOTES.model_dump_json().replace('"C2"', '"D2"'),
        json.dumps({**VOTES.model_dump(), "caption": "unsupported"}),
    ],
)
def test_reject_unbounded_and_untyped_votes(bad: str) -> None:
    with pytest.raises(ValueError):
        parse(bad)


def test_closed_response_and_binding() -> None:
    assert parse(VOTES.model_dump_json()) == VOTES
    assert interpret("visibility", VOTES.model_dump_json()) == ("parsed", None)
    images = (b"a", b"b", b"c")
    key = key_for(MODEL, "visibility", "stir", images)
    assert key not in {
        key_for(MODEL, "sequence", "stir", images),
        key_for(MODEL, "visibility", "add", images),
        key_for(MODEL, "visibility", "stir", images[::-1]),
    }
    with pytest.raises(ValueError):
        key_for(MODEL, "visibility", "stir", images[1:])


def test_time_tie_corroboration_and_no_carried_caption() -> None:
    op = example()
    assert select(op, VOTES, OLD, "direct") == Pick(cell="B1", feature="unknown")
    assert select(op, VOTES, OLD, "clue") == Pick(cell="B1", feature="unknown")
    assert select(op, VOTES, OLD, "confirm") == Pick(cell="B2", feature="unknown")
    assert select(op, VOTES, OLD, "rerank") == Pick(cell="B2", feature="unknown")
    assert select(op, VOTES, DECLINE, "confirm") == DECLINE
    missing = Pick(cell="A2", feature="unknown")
    assert select(op, VOTES, missing, "confirm") == DECLINE
    assert select(op, VOTES, missing, "rerank") == Pick(cell="B1", feature="unknown")
    votes = VOTES.model_copy(update={"B1": "missing", "B2": "missing"})
    assert select(op, votes, OLD, "direct") == DECLINE
    assert select(op, votes, OLD, "clue") == Pick(cell="C2", feature="unknown")


def test_failure_does_not_earn_credit_even_when_rule_would_abstain() -> None:
    for arm in POLICIES:
        for op in (
            example("Hear"),
            example("minutes"),
            example().model_copy(update={"scope": "non_use"}),
            example().model_copy(update={"scope": "completed"}),
        ):
            assert select(op, VOTES, OLD, arm) == DECLINE
            assert select(op, None, OLD, arm) is None
    assert select(example(), VOTES, None, "confirm") is None
    assert select(example(), VOTES, None, "rerank") is None
    op = example()
    broken = op.model_copy(update={"window": op.window.model_copy(update={"times": (1, 2)})})
    with pytest.raises(ValueError):
        select(broken, VOTES, OLD, "direct")


def test_promotion_checks_every_loss_and_cost_of_refusal() -> None:
    base = Counter(joint=1, selected=3, relevant=1, near=3, hidden_abstained=1)
    controls = {arm: base for arm in ("word", "line", "model")}
    candidate = Counter(joint=2, selected=3, relevant=2, near=3, hidden_abstained=2)
    assert eligible(candidate, controls, {})
    assert not eligible(candidate, controls, {"line": [["test", 0]]})
    for key, value in (
        ("failed", 1),
        ("extra_selected", 1),
        ("invalid_reference", 1),
        ("near", 2),
        ("joint", 1),
        ("selected", 6),
        ("hidden_abstained", 1),
    ):
        trial = candidate.copy()
        trial[key] = value
        assert not eligible(trial, controls, {})
