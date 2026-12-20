"""Temporal context must stay on its own row and never credit empty pixels."""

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
    from scripts.product.bracket_policy import ARMS, Verdict, parse, positions, select
    from scripts.product.bracket_trial import eligible, montage
    from scripts.product.sheets import HEIGHT, WIDTH
    from scripts.product.vision import LARGE_MODEL, interpret, key_for


def stir() -> Operation:
    return Operation(
        event=Event(
            word=0, line=0, begin=0, finish=4, term="stir", at_ms=950, end_ms=1050, qualified=False
        ),
        scope="mention",
        window=Window(
            word=0, start_ms=0, stop_ms=2125, times=(0, 500, 750, 1250, 1500, 2000), outside_line=()
        ),
    )


VERDICT = Verdict(A1="absent", A2="left", B1="motion", B2="motion", C1="still", C2="absent")
PRIOR = Pick(cell="B2", feature="tool")


def test_ordering_disallows_missing_and_retains_zero() -> None:
    rows = positions(stir())
    assert rows[0] == (None, 0, 375)
    assert rows[-1] == (1625, 2000, None)
    assert rows[2] == (375, 750, 1125)
    for field, choice in (("A1", "left"), ("C2", "right")):
        bad = VERDICT.model_copy(update={field: choice})
        for arm in ARMS:
            assert select(stir(), bad, PRIOR, arm) is None


def test_center_bracket_compares_contact_then_time_and_the_paired_choice() -> None:
    for arm in ARMS:
        chosen = select(stir(), VERDICT, PRIOR, arm)
        assert chosen is not None
        assert chosen.at == (1250 if arm == "context" else 750)
    other = Pick(cell="C1", feature="unknown")
    chosen = select(stir(), VERDICT, other, "context")
    assert chosen and chosen.at == 750
    still = VERDICT.model_copy(update={"B1": "absent", "B2": "absent"})
    only = select(stir(), still, PRIOR, "contact")
    assert only and only.at is None
    keep = select(stir(), still, PRIOR, "extend")
    assert keep and keep.at == 1500
    side = still.model_copy(update={"C1": "absent"})
    more = select(stir(), side, PRIOR, "extend")
    assert more and more.at == 125 and more.slot == "A2"
    no_center = select(stir(), side, PRIOR, "center")
    assert no_center and no_center.at is None


def test_failure_is_not_reclassified_as_refusal() -> None:
    op = stir().model_copy(update={"scope": "non_use"})
    assert select(stir(), VERDICT, None, "context") is None
    for arm in ARMS:
        assert select(op, None, PRIOR, arm) is None
        denied = select(op, VERDICT, PRIOR, arm)
        assert denied and denied.at is None
    with pytest.raises(ValueError):
        positions(
            stir().model_copy(update={"window": stir().window.model_copy(update={"times": (0,)})})
        )


def test_closed_temporal_output_and_input_receipts() -> None:
    raw = VERDICT.model_dump_json()
    assert parse(raw) == VERDICT
    assert interpret("brackets", raw) == ("parsed", None)
    for bad in (
        "",
        raw + "!",
        raw[:-1] + ',"A1":"motion"}',
        raw.replace("left", "2"),
        raw.replace("C2", "D2"),
        " " * 2048 + raw,
    ):
        with pytest.raises(ValueError):
            interpret("brackets", bad)
    pics = (b"A", b"B", b"C")
    key = key_for(LARGE_MODEL, "brackets", "stir", pics)
    assert key not in (
        key_for(LARGE_MODEL, "brackets", "stir", pics[::-1]),
        key_for(LARGE_MODEL, "sequence", "stir", pics),
    )
    with pytest.raises(ValueError):
        key_for(LARGE_MODEL, "brackets", "stir", pics[:1])


def test_exact_montage_order_and_empty_cells() -> None:
    rows = (positions(stir())[0], positions(stir())[-1])
    frames = {
        t: bytes([index]) * WIDTH * HEIGHT * 3 for index, t in enumerate((0, 375, 1625, 2000), 1)
    }
    result = montage(rows, frames)
    assert len(result) == 3 * 2 * WIDTH * HEIGHT * 3
    for row in range(2):
        for y in (0, HEIGHT - 1):
            start = (row * HEIGHT + y) * 3 * WIDTH * 3
            assert [result[start + c * WIDTH * 3] for c in range(3)] == (
                [128, 1, 2] if row == 0 else [3, 4, 128]
            )
    with pytest.raises(ValueError):
        montage(rows, {**frames, 0: b"bad"})


def test_conservative_eligibility_checks_all_four_controls() -> None:
    baseline = Counter(joint=1, relevant=2, selected=4, near=3, hidden_abstained=2)
    all_controls = {arm: baseline for arm in ("word", "line", "model", "rerank")}
    counts = Counter(joint=2, relevant=3, selected=4, near=3, hidden_abstained=2)
    assert eligible("center", counts, all_controls, {})
    assert not eligible("extend", counts, all_controls, {})
    for k in all_controls:
        assert not eligible("center", counts, all_controls, {k: [["test", 0]]})
    for k, value in (
        ("failed", 1),
        ("invalid_reference", 1),
        ("extra_selected", 1),
        ("relevant", 2),
        ("joint", 1),
        ("near", 2),
        ("hidden_abstained", 1),
    ):
        changed = counts.copy()
        changed[k] = value
        assert not eligible("center", changed, all_controls, {})


def test_extension_uses_its_own_grade_and_time_only() -> None:
    from scripts.product.bracket_trial import relevance

    centers = (0, 500, 750, 1250, 1500, 2000)
    row = "- - T+ T - -"
    assert relevance(750, centers, row, 3, {(3, 750): True}, True) is True
    assert relevance(1125, centers, row, 3, {(3, 1125): False}, True) is False
    assert relevance(1125, centers, row, 3, {}, False) is None
    assert relevance(750, centers, row, 3, {}, False) is True
    with pytest.raises(ValueError):
        relevance(1125, centers, row, 3, {}, True)
    with pytest.raises(ValueError):
        relevance(750, centers, row, 3, {(3, 750): False}, True)
