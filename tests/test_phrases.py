"""Regression checks for the development scorer, never production claims."""

import sys
from pathlib import Path

import pytest

from andaaz.contracts import Utterance
from andaaz.scoring import Annotation


def test_one_source_mention_cannot_receive_multiple_credits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.phrases import Pointer, grade

    lines = (
        Utterance(start_ms=1200, end_ms=4500, text="🍳 2 cups of rice"),
        Utterance(start_ms=15500, end_ms=18000, text="2 cups"),
    )
    item = Pointer.model_validate({"line": 0, "from": 3, "to": 9, "context": True})
    assert item.surface(lines) == "2 cups"
    with pytest.raises(ValueError):
        item.model_copy(update={"start": 1}).surface(lines)
    with pytest.raises(ValueError):
        item.model_copy(update={"end": 50}).surface(lines)
    ref = Annotation(
        quote="two cups of rice",
        measures=("two cups",),
        start=1400,
        end=4500,
        visible="speech",
        targets=(),
        unknown=False,
    )
    assert grade(lines, (ref,), [item], digits=False)["counts"]["correct"] == 0
    duplicate = grade(lines, (ref,), [item, item], digits=True)["counts"]
    assert duplicate["correct"] == 1 and duplicate["extra"] == 1
    assert grade(lines, (ref, ref), [item], digits=True)["counts"]["missing"] == 1
    late = Pointer.model_validate({"line": 1, "from": 0, "to": 6, "context": False})
    assert grade(lines, (ref,), [late], digits=True)["counts"]["correct"] == 0
