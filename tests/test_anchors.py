import sys
from pathlib import Path

import pytest


def test_anchors_never_accept_generated_text_or_displaced_references(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.anchor_contract import parse
    from scripts.product.anchors import grade
    from scripts.product.vision import MODEL, key_for

    assert parse('{"ids":[]}') == ()
    assert parse('{"ids":[1,2]}') == (1, 2)
    for invalid in (
        '{"ids":[1,1]}',
        '{"ids":[1,0]}',
        '{"ids":[true]}',
        '{"ids":[1.0]}',
        '{"ids":[-1]}',
        '{"ids":[1000]}',
        '{"ids":[1],"text":"add sugar"}',
        '{"ids":[],"ids":[1]}',
        '{"ids":[]} commentary',
        '{"ids":["1"]}',
        "x" * 1025,
    ):
        with pytest.raises(ValueError):
            parse(invalid)
    words = {i: (i * 10, i * 10 + 10) for i in range(4)}
    groups = [[0, 1], [3]]
    # Two markers pointing at the same action give only one match and one error.
    assert grade(groups, words, (0, 1, 2, 3)) == ({0: 0, 1: 3}, [1, 2])
    assert grade(groups, words, ()) == ({}, [])
    for invalid_ids in ((1, 1), (1, 4), (1, 0)):
        with pytest.raises(ValueError):
            grade(groups, words, invalid_ids)
    with pytest.raises(ValueError):
        grade([[0, 1], [1]], words, (1,))
    assert key_for(MODEL, "anchors", "[0]word", ()) != key_for(MODEL, "anchors", "[1]word", ())
    with pytest.raises(ValueError):
        key_for(MODEL, "anchors", "[0]word", (b"untrusted",))
