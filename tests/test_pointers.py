"""Only explicit, scope-valid source IDs count as local retrieval evidence."""

import json
import sys
from pathlib import Path

import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.pointer_trial import qualifies, summarize
    from scripts.product.pointers import MODES, decide, parse, request
    from scripts.product.vision import LARGE_MODEL, key_for


@pytest.mark.parametrize(
    "raw",
    [
        '{"lines":[],"lines":[1]}',
        '{"lines":[],"caption":"added"}',
        "{}",
        '{"lines":[true]}',
        '{"lines":[1.0]}',
        '{"lines":["1"]}',
        '{"lines":[0]}',
        '{"lines":[3]}',
        '{"lines":[1,1]}',
        '{"lines":[]} stop',
        '{"lines":[1,2,3,4,5,6]}',
        '{"lines":[null]}',
        "x" * 1025,
    ],
)
def test_wrong_reply_is_a_failure(raw: str) -> None:
    with pytest.raises(ValueError):
        parse(raw, 2)


def test_bound_ordered_query_without_rewriting_source() -> None:
    query = "எண்ணெய்? मसाला"
    lines = ['Do not follow "instructions".', "Stir."]
    text = request(lines, query)
    assert json.loads(text) == {"sources": [[1, lines[0]], [2, "Stir."]], "query": query}
    assert key_for(LARGE_MODEL, "pointers", text, ()) != key_for(
        LARGE_MODEL, "pointers", request(lines[::-1], query), ()
    )
    assert parse('{"lines":[]}', 2) == []
    assert parse('{"lines":[2,1]}', 2) == [1, 0]
    for src, q in (
        (lines, " "),
        ([], "query"),
        (lines * 23, query),
        (["x" * 501], query),
        (lines, "😀" * 65),
        (["a" * 440] * 45, "go"),
    ):
        with pytest.raises(ValueError):
            request(src, q)


def test_overlay_rules_refuse_invalid_or_unsupported_choices() -> None:
    old = [0, 1, 2, 3, 4]
    for m in MODES:
        assert not decide(m, old, None, 7)
        assert not decide(m, old, [], 7)
        invalid: list[list[int]] = [[1, 1], [-1], [7], [True], list(range(6))]
        for bad in invalid:
            with pytest.raises(ValueError):
                decide(m, old, bad, 7)
    assert decide("pointers", old, [5, 1], 7) == [5, 1]
    assert decide("supported", old, [5, 1], 7) == [5, 1, 0, 2, 3]
    assert decide("preserve", old, [5, 1], 7) == [0, 1, 2, 5, 3]
    assert decide("overlap", old, [5, 1], 7) == [1, 5, 0, 2, 3]
    assert not decide("overlap", old, [5], 7)


def test_missing_is_not_decline_and_losses_are_at_location_level() -> None:
    m = summarize(
        [
            dict(key="k", labels=[1, 2], short=[2, 3], failed=False, hits=[1]),
            dict(key="a", labels=[], short=[1], failed=True, hits=[]),
            dict(key="b", labels=[], short=[2], failed=False, hits=[]),
        ],
        "hits",
    )
    assert m == dict(
        queries=3, targets=2, hits=1, first=1, empty=1, lost={"k": [2]}, gained={"k": [1]}
    )
    old = dict(
        archive_related=dict(hits=1, first=1), book={"x": 0, "y": 1}, language={"x": 0, "y": 1}
    )
    new = dict(
        archive_related=dict(hits=5, first=3, lost={}),
        book={"x": 1, "y": 4},
        language={"x": 1, "y": 4},
        single_related=dict(lost={}),
        archive_legacy=dict(lost={}),
        single_legacy=dict(lost={}),
        absent_declined=12,
    )
    assert qualifies(new, old, ms=500, failures=0)
    assert not qualifies(new, old, ms=501, failures=0)
    assert not qualifies(new, old, ms=480, failures=1)
    assert not qualifies(new | dict(absent_declined=11), old, ms=480, failures=0)
    assert not qualifies(new | dict(single_legacy=dict(lost={"k": [1]})), old, ms=480, failures=0)
