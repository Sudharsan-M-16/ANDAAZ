"""Prevent token identity drift and hidden losses across decoder outputs."""

import sys
from pathlib import Path

import pytest

from andaaz.discovery import Event
from andaaz.locate import Word
from andaaz.scoring import Annotation

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.anchor_transfer import MODES, compare, eligible, hits, metrics, pair
    from scripts.product.events import Row, Sample


def target() -> Annotation:
    return Annotation(
        quote="mix",
        start=100,
        end=300,
        visible="clear",
        targets=((125, 250),),
        measures=(),
        unknown=False,
    )


def test_cannot_transfer_ordinal_or_claim_one_hit_twice() -> None:
    ref = target()
    term = Word(text=" Mix.", start_ms=100, end_ms=200)
    op = Event(
        line=0, word=2, begin=5, finish=8, term="mix", at_ms=150, end_ms=200, qualified=False
    )
    s = Sample("unit", (), ((term,),), (0, 125), 300, "a" * 64, [[0], [0]], (ref, ref))
    paired = pair(s, (op,), ((term,),))
    assert [r["match"] for r in paired] == [0, None]
    assert paired[1]["miss"] == "duplicate_assignment"
    for invalid in [dict(at_ms=300, end_ms=330), dict(term="add"), dict(at_ms=0, end_ms=100)]:
        assert pair(s, (op.model_copy(update=invalid),), ((term,),))[0]["miss"] == "outside_index"
    assert pair(s, (), ((),))[0]["miss"] == "missing_word_or_clock"


def test_temporal_joint_requires_same_visible_pair() -> None:
    ref = target()
    assert hits(1, ref, (125, 250), {(1, 125): False, (1, 250): True}) == dict(
        exact=[125], near=[125, 250], joint=[]
    )
    with pytest.raises(KeyError):
        hits(1, ref, (125,), {(0, 125): True})
    with pytest.raises(ValueError):
        hits(0, ref, (125, 125), {})
    assert not hits(0, ref, (2250,), {})["near"]


def study(found: tuple[bool, ...], *, runtime: int = 5) -> Row:
    cases: list[Row] = []
    for j, success in enumerate(found):
        r: Row = dict(ref=j, visible=True, match=j, miss=None)
        for key in MODES:
            r[key] = dict(joint=[125] if success else [], near=[125], exact=[125])
        cases.append(r)
    return dict(
        positions=[{} for _ in found],
        cases=cases,
        control_differences=[],
        metadata=dict(elapsed_ms=runtime),
    )


def test_do_not_trade_a_previous_hit_for_two_or_drop_missed_target() -> None:
    original = study((True, False, False))
    candidate = study((False, True, True))
    changes = compare(original, candidate)
    assert changes["lost_time_joint"] == [0]
    assert not eligible(metrics([original]), metrics([candidate]), {"example": changes})
    better = study((True, True, False))
    assert eligible(metrics([original]), metrics([better]), {"example": compare(original, better)})
    assert "time_veto" in compare(original, study((True, True, False), runtime=11))
    missing = original["cases"][1]
    missing.update(match=None, miss="outside_index")
    summary = metrics([original])
    assert summary["speech"]["recall"] == [2, 3]
    assert summary["visual"]["time"]["joint"] == [1, 3]
