import sys
from pathlib import Path

import pytest


def test_action_groups_keep_order_negation_and_clause_boundaries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.grouping import group

    words = [
        "Cook",
        "until",
        "thick",
        "then",
        "mix.",
        "Leave",
        "to",
        "cool",
        "and",
        "do",
        "not",
        "stir",
    ]
    ids = (0, 2, 4, 5, 7, 11)
    assert group(words, ids, "clause") == (0, 4, 5, 11)
    assert group(words, ids, "modifiers") == (0, 4, 5, 11)
    assert group(["Soak", "in", "salt", "water", "chop", "finely"], (0, 4), "modifiers") == (0, 4)
    assert group(["Sauté", "for", "five", "minutes"], (0, 3), "modifiers") == (0,)
    assert group(["Cook", "then", "wait", "five", "minutes"], (0, 4), "modifiers") == (0, 4)
    assert group(["Chop"], (), "clause") == ()
    for bad in ((2, 0), (0, 0), (-1,), (14,)):
        with pytest.raises(ValueError):
            group(words, bad, "clause")
