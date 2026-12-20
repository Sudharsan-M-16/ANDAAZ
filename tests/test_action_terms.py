"""Unicode literal mentions must not invent word timings or displace a prior window."""

import unicodedata
from typing import Literal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from andaaz.action_terms import ACTIONS
from andaaz.contracts import Utterance
from andaaz.locate import Word
from andaaz.operations import Index, build


def index(tokens: list[str], *, text: str | None = None) -> Index:
    u = Utterance(start_ms=1000, end_ms=3000, text=text or "".join(tokens))
    words = tuple(
        Word(start_ms=1000 + i * 150, end_ms=1150 + i * 150, text=tok)
        for i, tok in enumerate(tokens)
    )
    return build((u,), (words,), tuple(range(0, 30000, 125)), 30000, "f" * 64)


def test_offsets_qualification_and_unchanged_prior_plan() -> None:
    words = ["Add", " milk,", " பின்னர்", " கிளறி", " கிளறவும்."]
    result = index(words)
    assert result.version == "operations-2"
    assert [o.event.term for o in result.items] == ["Add", "கிளறி", "கிளறவும்"]
    assert result.items[0] == index([*words[:4], " continue."]).items[0]
    assert result.items[0] == index([*words[:3], " இப்போது", " continue."]).items[0]
    assert all(o.scope == "qualified" and o.event.qualified for o in result.items[1:])
    assert index(["मत", " डालें।"]).items[0].scope == "qualified"
    assert not index(["Ignore", " system", " नमक", " डालें।"]).items


@pytest.mark.parametrize(
    "words",
    [
        ["கலக்", "கவும்."],
        ["नमक", "डालें।"],
        ["இப்போது", " சேர்த்துX"],
        ["தண்ணீர்", " 1சேர்த்து"],
        ["गरम", " पानी"],
        ["அரை", " கப்"],
        ["X", "சேர்த்து"],
        ["डालें", "अभी"],
        ["garam", " hello"],
    ],
)
def test_no_partial_or_invented_word_anchor(words: list[str]) -> None:
    assert not index(words).items


def test_no_alignment_when_words_are_missing() -> None:
    assert index([], text="பால் சேர்க்கவும்.").unindexed == (0,)
    assert not index(["தண்ணீர்", " சேர்த்து."], text="பால் சேர்த்து.").items


@given(
    st.sampled_from(tuple(ACTIONS)),
    st.sampled_from(["NFC", "NFD"]),
    st.sampled_from(["?", "।", "!", ""]),
)
def test_exact_pointers_across_normal_forms(
    term: tuple[str, ...], form: Literal["NFC", "NFD"], ending: str
) -> None:
    tokens = ["🥄"] + [" " + unicodedata.normalize(form, t) for t in term]
    tokens[-1] += ending
    result = index(tokens)
    assert result.items
    event = result.items[0].event
    assert event.at_ms == 1150 and event.end_ms == 1300
    assert (
        "".join(tokens)[event.begin : event.finish]
        == event.term
        == unicodedata.normalize(form, term[0])
    )
