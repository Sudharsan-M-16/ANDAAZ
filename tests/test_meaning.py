"""The scorer and retrieval boundary work without external weights in CI."""

import json
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest

from andaaz.meaning import CONFIG, DIM, REV, Encoder, Matrix, Tokens, ordered, pool, prompt, rank

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product import meaning_assets as assets
    from scripts.product.meaning_score import interval, literal, summary, tokens
    from scripts.product.meaning_trial import batch


class Synthetic:
    def __init__(self, fail: float | None = None) -> None:
        self.fail = fail

    def run(self, names: list[str], inputs: dict[str, Tokens]) -> list[Matrix]:
        assert names == ["last_hidden_state"]
        assert inputs["attention_mask"].tolist() == [[1, 1, 0], [1, 1, 1]]
        assert inputs["input_ids"].tolist() == [[0, 2, 1], [0, 4, 2]]
        assert not inputs["token_type_ids"].any()
        values = np.zeros((2, 3, DIM), dtype=np.float32)
        values[:, 0, 0] = 1
        values[:, 1, 1] = 1
        values[0, 2, 0] = 200
        values[1, 2, 0] = 1
        if self.fail is not None:
            values.fill(self.fail)
        return [values]


def test_masked_exact_normalization_and_stable_ties() -> None:
    vectors = pool([[0, 2], [0, 4, 2]], Synthetic())
    assert np.allclose(vectors[0, :2], [2**-0.5] * 2)
    assert np.allclose(vectors[1, :2], [2 / 5**0.5, 1 / 5**0.5])
    assert rank(vectors, vectors[:1]) == [(0, 1000000), (1, 948683)]
    assert rank(np.repeat(vectors[:1], 6, axis=0), vectors[:1]) == [(i, 1000000) for i in range(5)]
    assert ordered([5, 6], [3, 6, 7, 2, 0], 8) == [5, 6, 3, 7, 2]
    for prior in ([7], [0, 0], [1, -1]):
        with pytest.raises(ValueError):
            ordered(prior, [2], 7)


def test_malformed_tokens_and_model_outputs_declined() -> None:
    for ids in ([], [0, 11, 3], [0, -1, 2], [0, *([5] * 511), 2]):
        with pytest.raises(ValueError):
            pool([ids], Synthetic())
    for v in [float("nan"), float("inf"), 0.0]:
        with pytest.raises(ValueError):
            pool([[0, 2], [0, 4, 2]], Synthetic(v))
    v = np.ones((1, DIM), dtype=np.float32)
    with pytest.raises(ValueError):
        rank(v, v)
    with pytest.raises(ValueError):
        Encoder(b"untested", b"assets")
    for text in (" ", "x\x00y", "a" * 4097):
        with pytest.raises(ValueError):
            prompt("query", text)
    assert prompt("query", "சூடு") == "query: சூடு"
    assert prompt("passage", "पानी") == "passage: पानी"


def test_no_hit_zero_overlap_missing_or_harmful_fill() -> None:
    words = [tokens("வெங்காயம் தண்ணீர்"), tokens("தண்ணீர்")]
    assert literal(words, "தண்ணீர்") == [1, 0]
    assert literal(words, "गरम पानी") == []
    example = dict(key="1", labels=[1, 2], concept=[1], dense=[2], fill=[1, 2], intent="x")
    negative = dict(example, key="2", labels=[], concept=[], fill=[1])
    counts = summary([example, negative])
    assert counts["dense"]["lost_ids"] == ["1"]
    assert counts["fill"]["lost"] == 0 and counts["fill"]["recovered"] == 2
    assert counts["fill"]["returned"] == 2 and counts["fill"]["any_hit"] == 1
    assert interval([example]) == [0.5, 0.5]
    with pytest.raises(ValueError):
        interval([negative])


def test_registry_stops_changed_origin_or_weights() -> None:
    data = dict(
        id=assets.REPO,
        sha=REV,
        cardData=dict(license="mit"),
        private=False,
        gated=False,
        disabled=False,
        securityRepoStatus=dict(scansDone=True, filesWithIssues=[]),
        siblings=[
            dict(rfilename=n, size=a, lfs=dict(size=a, sha256=b))
            for n, (a, b) in assets.ASSETS.items()
        ],
    )
    assets.validate(data)
    for patch in (
        dict(gated=True),
        dict(securityRepoStatus=dict(scansDone=False, filesWithIssues=[])),
        dict(sha="other"),
        dict(cardData=dict(license="unreviewed")),
    ):
        with pytest.raises(ValueError):
            assets.validate(data | patch)
    broken = json.loads(json.dumps(data))
    broken["siblings"][0]["lfs"]["sha256"] = CONFIG
    with pytest.raises(ValueError):
        assets.validate(broken)


class Fake(Encoder):
    def __init__(self) -> None:
        pass

    def encode(self, texts: Sequence[str], role: str) -> Matrix:
        return pool([[0, 2], [0, 4, 2]], Synthetic())


def test_cache_only_replay_rejects_wrong_role_and_corruption(tmp_path: Path) -> None:
    texts = ["a", "b"]
    with pytest.raises(ValueError):
        batch(tmp_path, "query", texts, None)
    v, t, fresh = batch(tmp_path, "query", texts, Fake())
    assert fresh
    v2, t2, fresh = batch(tmp_path, "query", texts, None)
    assert not fresh and t == t2 and np.array_equal(v, v2)
    with pytest.raises(ValueError):
        batch(tmp_path, "passage", texts, None)
    p = next(tmp_path.glob("*.json"))
    data = json.loads(p.read_bytes())
    data["us"] += 1
    p.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        batch(tmp_path, "query", texts, Fake())
