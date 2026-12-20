"""Source identity and scoring gates for the explicitly invoked development trial."""

import sys
from pathlib import Path

import pytest

from andaaz.contracts import Utterance
from andaaz.discovery import Event
from andaaz.operations import Operation
from andaaz.sequence import SLOTS, Pick, parse, prompt
from andaaz.windows import Window

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.sequence_trial import outcome, validate
    from scripts.product.vision import MODEL, key_for


@pytest.mark.parametrize(
    "raw",
    [
        '{"cell":"A1","cell":"C1","feature":"lid"}',
        '{"cell":"A3","feature":"lid"}',
        '{"cell":"A1","feature":"powder","unit":"cup"}',
        '{"cell":"none","feature":"tool"}',
        '{"cell":"A2","feature":"safe to eat"}',
        '{"cell":"A1","feature":"pieces"}\\nprose',
        "x" * 10000,
    ],
)
def test_untrusted_sequence_answer(raw: str) -> None:
    with pytest.raises(ValueError):
        parse(raw)


def test_empty_failed_or_irrelevant_turn_cannot_be_credited() -> None:
    def check(pick: Pick | None, *, hidden: bool) -> dict[str, int]:
        return outcome(
            pick,
            at=1 if pick and pick.cell != "none" else None,
            visible=not hidden,
            matched=True,
            distance=None if hidden else 0,
            relevant=False,
            supported=True,
        )

    assert not check(None, hidden=True)["hidden_abstained"]
    assert check(Pick(cell="none", feature="unknown"), hidden=True)["hidden_abstained"]
    counts = check(Pick(cell="A1", feature="stream"), hidden=False)
    assert counts["exact"] and counts["supported"] and not counts["joint"] and not counts["useful"]


def test_grounding_is_exact_and_image_order_matters() -> None:
    line = Utterance(start_ms=0, end_ms=500, text="Add water then stir.")
    e = Event(word=0, line=0, begin=0, finish=3, term="Add", at_ms=1, end_ms=100, qualified=False)
    w = Window(
        word=0,
        start_ms=0,
        stop_ms=2000,
        times=(0, 125, 250, 375, 500, 625),
        outside_line=(500, 625),
    )
    op = Operation(event=e, scope="mention", window=w)
    text = prompt(op, line)
    assert '"marked": "Add"' in text
    for t, cell in zip(w.times, SLOTS, strict=True):
        assert Pick(cell=cell, feature="unknown").time(op) == t
    assert key_for(MODEL, "sequence", text, (b"a", b"b", b"c")) != key_for(
        MODEL, "sequence", text, (b"b", b"a", b"c")
    )
    with pytest.raises(ValueError):
        prompt(op, line.model_copy(update={"text": "Run now."}))
    with pytest.raises(ValueError):
        prompt(op.model_copy(update={"window": w.model_copy(update={"times": (0,)})}), line)


def test_all_pregraded_sequence_positions_retain_original_grades() -> None:
    manifest = validate()
    assert sum(len(items) for items in manifest["recordings"].values()) == 43
