"""Short-span matches can only navigate back to an original line."""

import numpy as np
import pytest

from andaaz.meaning import DIM, Matrix
from andaaz.passages import PassageIndex, pieces


def vector(j: int) -> Matrix:
    result = np.zeros((1, DIM), dtype=np.float32)
    result[0, j] = 1
    return result


def test_overlapping_passages_are_bounded_and_keep_unicode() -> None:
    assert pieces("Salt.") == ("Salt.",)
    text = "பிறகு தண்ணீர் சேர்க்கவும்। Mix well, and stir. Always check the pan."
    parts = pieces(text)
    assert parts[:3] == (text, "பிறகு தண்ணீர் சேர்க்கவும்", "Mix well")
    assert all(p in text for p in parts)
    words = [f"w{i}" for i in range(100)]
    line = " ".join(words)
    result = pieces(line)
    assert result == pieces(line) and len(result) == len(set(result)) == 12
    assert result[0] == line and result[-1] == " ".join(words[-8:])
    with pytest.raises(ValueError):
        pieces(" ")


def test_collapse_lexical_prefix_and_scope() -> None:
    # The two best spans are from one line. It can appear only once.
    raw = np.vstack([vector(i) for i in range(8)])
    doc = PassageIndex(
        raw, [np.vstack([vector(0), vector(6), vector(6)]), *[vector(i) for i in range(1, 8)]]
    )
    ranked = doc.search(vector(6))
    assert ranked["whole"][0] == 6
    assert ranked["short"][:2] == [0, 6]
    assert all(len(t) == len(set(t)) == 5 for t in ranked.values())
    scoped = PassageIndex(raw[1:4], [vector(i) for i in range(1, 4)])
    assert all(t == [0, 1, 2] for t in scoped.search(vector(6)).values())


def test_candidates_validate_every_scope_and_query() -> None:
    with pytest.raises(ValueError):
        PassageIndex(vector(0), [])
    with pytest.raises(ValueError):
        PassageIndex(vector(0), [np.vstack([vector(0)] * 13)])
    one = PassageIndex(vector(0), [vector(1)])
    assert all(r == [0] for r in one.search(vector(0)).values())
    for bad in [vector(0) * 0, np.vstack([vector(0), vector(0)]), vector(0) * np.nan]:
        with pytest.raises(ValueError):
            one.search(bad)
