"""Private navigation tests with local synthetic lookup and no model weights."""

import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest

from andaaz.contracts import Utterance
from andaaz.library import Origin, Shelf, assemble
from andaaz.meaning import DIM, Encoder, Matrix, Role

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts import related


class Synthetic(Encoder):
    def __init__(self) -> None:
        self.calls = 0

    def encode(self, texts: Sequence[str], role: Role) -> Matrix:
        self.calls += 1
        v = np.zeros((len(texts), DIM), dtype=np.float32)
        v[:, 0] = 1
        return v


def shelf() -> Shelf:
    base = Origin(
        title="test",
        credit="test",
        source="a" * 64,
        proxy="b" * 64,
        length_ms=30000,
        offset_ms=0,
        language="en",
        kind="HUMAN",
        revision="5" * 64,
        engine=None,
    )
    other = base.model_copy(update=dict(source="c" * 64, proxy="d" * 64))
    lines = (
        Utterance(start_ms=0, end_ms=2000, text="Add salt."),
        Utterance(start_ms=5000, end_ms=7100, text="Add milk."),
    )
    return Shelf(
        chapters=tuple(
            assemble(src, lines, ((), ()), tuple(range(0, 30000, 125))) for src in (base, other)
        )
    )


def test_locations_scope_binding_deduplication_and_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    doc = shelf()
    fn = related.locator
    code = fn(doc, [3, 2])
    assert code.startswith("@") and code.endswith(".3.2") and "milk" not in code
    assert code != fn(Shelf(chapters=tuple(reversed(doc.chapters))), [3, 2])
    for bad in ([], [1, 1], [4], [-1]):
        with pytest.raises(ValueError):
            fn(doc, bad)
    stub = Synthetic()
    with pytest.raises(ValueError):
        related.Navigator(doc, 2, lambda: None, lambda: stub)
    search = related.Navigator(doc, 1, lambda: None, lambda: stub)

    def answer(data: Shelf, text: str, book: int | None) -> list[int]:
        assert (data, book) == (doc, 1)
        return [3] if text == "milk" else [1]

    monkeypatch.setattr(related, "concepts", answer)
    with pytest.raises(ValueError):
        search.find("x" * 129)
    with pytest.raises(ValueError, match="scope"):
        search.find("salt")
    assert stub.calls == 1
    for _ in range(related.LIMIT - 1):
        assert search.find("milk") == [3, 2]
    with pytest.raises(ValueError, match="limit"):
        search.find("milk")


def test_preparation_and_disclosure_require_active_source(monkeypatch: pytest.MonkeyPatch) -> None:
    allowed = False

    def verify() -> None:
        if not allowed:
            raise ValueError("withdrawn")

    model = Synthetic()
    doc = shelf()
    with pytest.raises(ValueError, match="withdrawn"):
        related.Navigator(doc, None, verify, lambda: model)
    assert model.calls == 0
    allowed = True
    search = related.Navigator(doc, None, verify, lambda: model)

    def revoke(data: Shelf, text: str, book: int | None) -> list[int]:
        nonlocal allowed
        allowed = False
        return []

    monkeypatch.setattr(related, "concepts", revoke)
    with pytest.raises(ValueError, match="withdrawn"):
        search.find("salt")
    with pytest.raises(ValueError, match="withdrawn"):
        search.find("salt")


def test_short_passages_rank_original_lines_once_and_keep_scope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from andaaz.passages import PassageIndex, pieces

    class PieceModel(Synthetic):
        def encode(self, texts: Sequence[str], role: Role) -> Matrix:
            assert role == "query"
            if len(texts) > 1:
                assert len(set(texts)) == len(texts)
            out = super().encode(texts, role)
            for i, text in enumerate(texts):
                if text in ("water", "mix water"):
                    out[i, :2] = [0, 1]
            return out

    model = PieceModel()
    phrases = ["Add salt.", "Add milk, mix water, add salt."]
    groups = [model.encode(pieces(t), "query") for t in phrases]
    expected = PassageIndex(np.vstack([g[0] for g in groups]), groups)
    assert expected.search(model.encode(["water"], "query"))["short"] == [1, 0]
    ch = shelf().chapters[0]
    revised = assemble(
        ch.origin,
        tuple(
            q.line.model_copy(update={"text": s}) for s, q in zip(phrases, ch.quotes, strict=True)
        ),
        ((), ()),
        tuple(range(0, 30000, 125)),
    )
    doc = Shelf(chapters=(shelf().chapters[1], revised))
    prefix: list[int] = []

    def exact(*_: object) -> list[int]:
        return prefix

    monkeypatch.setattr(related, "concepts", exact)
    search = related.Navigator(doc, 1, lambda: None, lambda: model, short=True)
    assert search.find("water") == [3, 2]
    all_rows = related.Navigator(doc, None, lambda: None, lambda: model, short=True)
    assert all_rows.find("water") == [3, 0, 1, 2]
    prefix = [2]
    assert search.find("water") == [2, 3]
    prefix = [0]
    with pytest.raises(ValueError, match="scope"):
        search.find("water")
