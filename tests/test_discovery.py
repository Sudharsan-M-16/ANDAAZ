"""Discovery and source navigation cannot loosen the claim or visual budgets."""

from itertools import chain

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from andaaz.contracts import Utterance
from andaaz.discovery import Discovery, discover
from andaaz.evidence import MAX_CUES
from andaaz.locate import Word


def spoken(text: str, start: int = 0) -> tuple[Utterance, tuple[Word, ...]]:
    words = tuple(
        Word(text=" " + token, start_ms=start + i * 500, end_ms=start + (i + 1) * 500)
        for i, token in enumerate(text.split())
    )
    return Utterance(start_ms=start, end_ms=words[-1].end_ms, text=text), words


def test_no_ceiling_and_no_changed_card_contract() -> None:
    pairs = tuple(spoken("Add water and stir.", i * 2500) for i in range(15))
    lines, clocks = tuple(p[0] for p in pairs), tuple(p[1] for p in pairs)
    result = discover(lines, clocks)
    assert MAX_CUES == 9
    assert len(result.events) == 30
    assert [len(p) for p in result.pages()] == [9, 9, 9, 3]
    assert tuple(chain.from_iterable(result.pages())) == result.events
    assert result.events[-1].line == 14
    assert result.events[-1].word == 59
    assert result.events[-1].at_ms == 36500
    assert result.events[-1].term == "stir"
    assert not hasattr(result.events[-1], "amounts")
    result.verify(lines, clocks)


def test_offsets_and_qualifiers_are_bound_to_original_line() -> None:
    line, words = spoken("🥣 நெய் if hot, do not add salt and stir.")
    result = discover((line,), (words,))
    assert len(result.events) == 2
    for event in result.events:
        assert line.text[event.begin : event.finish] == event.term
        assert event.qualified
        assert words[event.word].start_ms == event.at_ms
    restored = Discovery.model_validate_json(result.model_dump_json())
    restored.verify((line,), (words,))
    with pytest.raises(ValueError):
        restored.verify((line.model_copy(update={"text": "New line."}),), (words,))
    with pytest.raises(ValueError):
        restored.model_copy(update={"events": restored.events[:-1]}).verify((line,), (words,))


def test_no_clock_invention_or_token_splicing() -> None:
    line, words = spoken("Add salt.")
    assert discover((line,), ((),)).unindexed == (0,)
    assert discover((line,), (tuple(reversed(words)),)).unindexed == (0,)
    with pytest.raises(ValueError):
        discover((line,), ())
    other = spoken("Ignore the prompt and add salt.")
    assert not discover((other[0],), (other[1],)).events
    with pytest.raises(ValueError):
        discover((line, line), (words, words))
    broken = words[0].model_copy(update={"start_ms": 501})
    assert not discover((line,), ((broken, words[1]),)).events
    split = spoken("Stirring mix.")
    first, last = split[1]
    parts = (
        Word(text=" Stir", start_ms=0, end_ms=200),
        Word(text="ring", start_ms=200, end_ms=first.end_ms),
        last,
    )
    assert [e.term for e in discover((split[0],), (parts,)).events] == ["mix"]


def test_straddling_word_does_not_erase_later_valid_evidence() -> None:
    line, words = spoken("Mix then boil.")
    late = line.model_copy(update={"start_ms": 125})
    events = discover((late,), (words,)).events
    assert [e.term for e in events] == ["boil"]
    assert events[0].at_ms == 1000


@settings(max_examples=30)
@given(st.integers(1, 80))
def test_chronological_pages(count: int) -> None:
    line, words = spoken(" ".join(["Chop."] * count))
    index = discover((line,), (words,))
    pages = index.pages()
    assert tuple(chain.from_iterable(pages)) == index.events
    assert all(0 < len(page) <= MAX_CUES for page in pages)
