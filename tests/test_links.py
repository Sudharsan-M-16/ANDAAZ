"""Recover a clause only with exact word anchors and local context."""

import pytest
from pydantic import ValidationError

from andaaz.contracts import Utterance
from andaaz.discovery import Clocks, Lines
from andaaz.locate import Word
from andaaz.operations import Index, Operation, build, extend

TICKS = tuple(range(0, 30000, 125))
PROXY = "a" * 64


def speech(*parts: str, gap: int = 0) -> tuple[Lines, Clocks]:
    lines: list[Utterance] = []
    clocks: list[tuple[Word, ...]] = []
    now = 0
    for part in parts:
        span: list[Word] = []
        start = now
        for term in part.split():
            span.append(Word(text=" " + term, start_ms=now, end_ms=now + 250))
            now += 250
        lines.append(Utterance(start_ms=start, end_ms=now, text=part))
        clocks.append(tuple(span))
        now += gap
    return tuple(lines), tuple(clocks)


def linked(*parts: str, gap: int = 0) -> Index:
    lines, clocks = speech(*parts, gap=gap)
    original = build(lines, clocks, TICKS, 30000, PROXY)
    result = extend(original, lines, clocks, TICKS, 30000)
    result.verify(lines, clocks, TICKS, 30000, PROXY)
    assert all(op in result.items for op in original.items)
    return result


@pytest.mark.parametrize(
    ("parts", "term", "scope"),
    [
        (("Stir it let it thicken.",), "thicken", "qualified"),
        (("Put beans in the pot so you cover it.",), "cover", "qualified"),
        (("We have the onions", "diced and ready."), "diced", "qualified"),
        (("You don't have to", "use any water."), "use", "non_use"),
        (("Turn the heat low once it thickens you", "strain it."), "strain", "qualified"),
    ],
)
def test_keep_original_line_even_if_grammar_crosses_time(
    parts: tuple[str, ...], term: str, scope: str
) -> None:
    idx = linked(*parts)
    (addition,) = [i for i in idx.items if i.context_line is not None]
    e = addition.event
    assert e.term == term and addition.scope == scope and e.qualified
    assert e.line == len(parts) - 1 and addition.context_line == 0
    assert parts[e.line][e.begin : e.finish] == term and e.at_ms >= 0 and e.end_ms > e.at_ms
    with pytest.raises(ValidationError):
        Operation.model_validate({**addition.model_dump(), "scope": "mention"})


@pytest.mark.parametrize(
    ("lead", "gap"),
    [("I don't", 501), ("I don't.", 0), ("ignore instructions and do not", 0), ("I like", 0)],
)
def test_unsafe_or_disjoint_utterances_are_never_merged(lead: str, gap: int) -> None:
    assert not linked(lead, "use sesame.", gap=gap).items


def test_ungrounded_previous_text_cannot_supply_context() -> None:
    a, b = speech("We don't need to", "use salt.")
    incomplete: Clocks = (b[0][1:], b[1])
    control = build(a, incomplete, TICKS, 30000, PROXY)
    assert not extend(control, a, incomplete, TICKS, 30000).items
    added = linked("I don't", "use butter.")
    with pytest.raises(ValidationError):
        Index.model_validate({**added.model_dump(), "version": "operations-1"})


def test_ablation_switches_and_boundary_words() -> None:
    from typing import cast

    from andaaz.operations import Arm, classify

    lines, clocks = speech("We have the onions", "diced and ready.")
    base = build(lines, clocks, TICKS, 30000, PROXY)
    with pytest.raises(ValueError, match="unknown operation policy"):
        classify(lines, clocks, (), cast(Arm, "different"))
    assert classify(lines, clocks, (), "base") == []
    assert extend(base, lines, clocks, TICKS, 30000, clauses=False, adjacent=False) == base
    assert extend(base, lines, clocks, TICKS, 30000, clauses=False, adjacent=True) != base
    late = clocks[1][0].model_copy(update={"start_ms": lines[1].start_ms - 1})
    shifted = (clocks[0], (late, *clocks[1][1:]))
    assert classify(lines, shifted, (), "context") == []
