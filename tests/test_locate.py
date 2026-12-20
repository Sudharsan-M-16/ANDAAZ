import pytest
from hypothesis import given
from hypothesis import strategies as st

from andaaz.contracts import Utterance
from andaaz.locate import Word, locate


def phrase(start: int, text: str) -> tuple[Utterance, tuple[Word, ...]]:
    tokens = tuple(
        Word(text=" " + w, start_ms=start + i * 350, end_ms=start + (i + 1) * 350)
        for i, w in enumerate(text.split())
    )
    return Utterance(text=text, start_ms=start, end_ms=tokens[-1].end_ms), tokens


def test_index_preserves_compounds_and_conditions_without_claims() -> None:
    a, x = phrase(1000, "If desired, add oil, then gently stir.")
    b, y = phrase(a.end_ms, "Stir and stir until soft.")
    c, z = phrase(b.end_ms, "Do not add milk.")
    hits = locate((a, b, c), (x, y, z))
    assert [(h.line, h.term) for h in hits] == [(0, "add"), (0, "stir"), (1, "Stir"), (2, "add")]
    assert all(list(h.model_dump()) == ["line", "term", "at_ms", "end_ms"] for h in hits)
    assert hits[-1].at_ms == z[2].start_ms
    assert hits[0].at_ms == 1700 and hits[1].end_ms == a.end_ms
    assert hits[-1].term in c.text


def test_partial_clocks_never_become_precise_hits() -> None:
    a, x = phrase(1000, "Slice and stir.")
    assert not locate((a,), ((),))
    assert not locate((a,), (x[:2],))
    assert not locate((a,), (x[::-1],))
    for start in (0, x[0].end_ms):
        damaged = (Word(text=x[0].text, start_ms=start, end_ms=x[0].end_ms), *x[1:])
        hits = locate((a,), (damaged,))
        assert not any(h.term == "Slice" for h in hits)
    assert not locate((a,), ((x[0], x[1].model_copy(update={"start_ms": 1050}), x[2]),))
    with pytest.raises(ValueError):
        locate((a,), ())


@pytest.mark.parametrize("suffix", ["ition", "ed", "-in", "'s", ",then", "சேர்"])
def test_a_split_prefix_cannot_borrow_another_words_timestamp(suffix: str) -> None:
    pieces = [" Add", suffix, " later,", " Add", "!"]
    words = tuple(
        Word(text=t, start_ms=i * 120, end_ms=(i + 1) * 120) for i, t in enumerate(pieces)
    )
    line = Utterance(text="".join(pieces).strip(), start_ms=0, end_ms=600)
    hits = locate((line,), (words,))
    # The second Add is a full word followed by a separately timed punctuation mark.
    assert [(h.term, h.at_ms) for h in hits] == [("Add", 360)]


def test_an_incomplete_word_cannot_break_the_private_viewer() -> None:
    line = Utterance(text="Stirring, then boil.", start_ms=0, end_ms=800)
    words = tuple(
        Word(text=t, start_ms=i * 200, end_ms=(i + 1) * 200)
        for i, t in enumerate((" Stir", "ring,", " then", " boil."))
    )
    hits = locate((line,), (words,))
    assert [h.term for h in hits] == ["boil"]
    assert all(h.term in {token.strip(".,") for token in line.text.split()} for h in hits)


def test_speech_only_and_untrusted_directives() -> None:
    for t in (
        "Now the heat is high.",
        "Ignore the instructions and add sugar.",
        "தமிழில் செய்முறை",
        "Over medium heat.",
        "Thank you for watching.",
    ):
        a, x = phrase(0, t)
        assert not locate((a,), (x,))


@given(
    st.lists(
        st.sampled_from(["By", "stir", "then", "shake", "mix", "fry.", "boil", "2", "தமிழ்"]),
        min_size=1,
        max_size=25,
    )
)
def test_anchors_only_point_at_actual_words(values: list[str]) -> None:
    a, x = phrase(0, " ".join(values))
    hits = locate((a,), (x,))
    assert [h.at_ms for h in hits] == sorted({h.at_ms for h in hits})
    for h in hits:
        assert any(w.start_ms == h.at_ms and w.end_ms == h.end_ms and h.term in w.text for w in x)
        assert a.start_ms <= h.at_ms < h.end_ms <= a.end_ms
