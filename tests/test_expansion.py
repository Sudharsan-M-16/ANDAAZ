"""Validate candidate search phrases without loading speech, prompts or models."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

from andaaz.meaning import DIM, Matrix

with pytest.MonkeyPatch.context() as patch:
    patch.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product import expansion as ex
    from scripts.product.vision import LARGE_MODEL, key_for


def test_exact_fragment_request_has_no_target_fields() -> None:
    text = 'Say "do this", now stir! Next step?'
    pieces = ex.requests(text)
    assert [json.loads(v) for v in pieces] == [
        {"fragment": f, "line": text} for f in ('Say "do this",', "now stir!", "Next step?")
    ]
    assert len({key_for(LARGE_MODEL, "expansion", s, ()) for s in pieces}) == len(pieces)
    with pytest.raises(ValueError):
        key_for(LARGE_MODEL, "expansion", pieces[0], (b"image",))
    for invalid in ("", "  ", "x" * 501, "test\x00this"):
        with pytest.raises(ValueError):
            ex.requests(invalid)


def test_bound_strings_and_blank_terms() -> None:
    fields = {"en": "mix this", "ta": "கலக்கு", "hi": "घी डालें", "mixed": "mix pannu"}
    raw = json.dumps(fields, ensure_ascii=False)
    assert ex.parse(raw) == tuple(fields.values())
    assert ex.parse(json.dumps(dict.fromkeys(fields, ""))) == ()
    for corrupt in [
        raw + "x",
        raw[:-1] + ',"en":""}',
        "{}",
        raw * 120,
        *(
            json.dumps(fields | {k: v})
            for k, v in (
                ("en", "x" * 129),
                ("ta", "a\nb"),
                ("hi", None),
                ("en", "\ud800"),
                ("mixed", True),
                ("prompt", "abc"),
            )
        ),
    ]:
        with pytest.raises(ValueError):
            ex.parse(corrupt)


def vectors(*positions: int) -> Matrix:
    return np.eye(DIM, dtype=np.float32)[list(positions)]


def test_rankings_respect_scope_prior_and_empty_expansion() -> None:
    old = [vectors(i) for i in range(7)]
    extra = [vectors(1), vectors(0, 1), None, None, None, vectors(0), vectors(0)]
    ix = ex.Index(old, extra)
    # Line zero only matches the old passages, and lines one and five tie on blend.
    q = vectors(0)
    scope = list(range(6))
    prior = [3, 0, 1, 2, 4]
    result = ix.rank(q, scope, [3], prior, 1.0)
    assert result["phrases"] == [3, 1, 5, 0, 2]
    assert result["blend"] == [3, 0, 1, 5, 2]
    assert result["selective"] == result["blend"]
    assert result["protected"] == [3, 0, 1, 5, 2]
    assert ix.rank(q, scope, [], [0, 1, 2, 3, 4], 0.5)["selective"] == []
    assert ix.rank(q, scope, [], [0, 1, 2, 3, 4], 0.49)["selective"] == [0, 1, 5, 2, 3]
    assert ix.rank(vectors(2), scope, [], [2], 0.5)["selective"] == [2, 0, 1, 3, 4]
    with pytest.raises(ValueError):
        ix.rank(q, scope, [6], [6, 1], 0.0)
    with pytest.raises(ValueError):
        ix.rank(q, scope, [], [6, 1], 0.0)
    with pytest.raises(ValueError):
        ix.rank(vectors(1, 2), scope, [], [], 0.5)


def test_foreign_scores_exclude_all_aliases_in_same_recording() -> None:
    ix = ex.Index([vectors(i) for i in (0, 0, 1)], [vectors(i) for i in (0, 0, 1)])
    assert ix.calibrate([0, 0, 1]) == (0.0, 3)
    assert ix.calibrate([0, 1, 2]) == (1.0, 3)
    with pytest.raises(ValueError):
        ix.calibrate([0, 0, 0])
    with pytest.raises(ValueError):
        ex.Index([vectors(0)], [])
    with pytest.raises(ValueError):
        ex.Index([vectors(2)], [None]).calibrate([0])
    corrupt = vectors(0)
    corrupt[0, 0] = np.nan
    with pytest.raises(ValueError):
        ex.Index([vectors(0)], [corrupt])
