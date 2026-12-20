"""Synthetic invariants only. No model files or external services in the unit gate."""

import hashlib
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from andaaz.discovery import Event
from andaaz.operations import Operation
from andaaz.scoring import Annotation
from andaaz.sequence import Pick
from andaaz.windows import Window

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product import dual_assets
    from scripts.product.dual_assets import REPO, REV, TEXT, VISION, checked, review
    from scripts.product.dual_encoder import (
        DIM,
        Encoder,
        Vector,
        canonical,
        normalize,
        resize,
        similarity,
    )
    from scripts.product.dual_score import PAIRS, Probe, assess, decision, rank
    from scripts.product.dual_trial import Scores, focus


def scores() -> Scores:
    return Scores(
        word=0,
        times=(0, 125, 250, 375, 500, 625),
        raw=(1, 1, 0, 0, 0, 0),
        action=(0, 0, 10000, 0, 0, 0),
        features=((20000, 10000, 0, 0, 0, 0, 0, 0, 0, 9999),) * 6,
    )


def test_registry_and_raw_asset_pins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    meta: dict[str, Any] = dict(
        id=REPO,
        sha=REV,
        gated=False,
        private=False,
        disabled=False,
        cardData=dict(license="apache-2.0", base_model=dual_assets.BASE),
        securityRepoStatus=dict(scansDone=True, filesWithIssues=[]),
        siblings=[
            dict(rfilename=k, size=n, lfs=dict(sha256=sha))
            for k, (n, sha) in dual_assets.ASSETS.items()
        ],
    )
    review(REPO, REV, meta)
    for bad in (
        dict(sha="latest"),
        dict(cardData=dict(license="unknown")),
        dict(securityRepoStatus=dict(scansDone=False)),
        dict(securityRepoStatus=dict(scansDone=True, filesWithIssues=["x"])),
        dict(siblings=meta["siblings"] * 2),
    ):
        with pytest.raises(ValueError):
            review(REPO, REV, meta | bad)
    meta["siblings"][1]["lfs"]["sha256"] = "x"
    with pytest.raises(ValueError):
        review(REPO, REV, meta)
    monkeypatch.setattr(dual_assets, "LOCAL", tmp_path)
    monkeypatch.setitem(dual_assets.ASSETS, TEXT, (4, hashlib.sha256(b"unit").hexdigest()))
    file = dual_assets.path(TEXT)
    file.write_bytes(b"unit")
    assert checked(TEXT) == b"unit"
    file.write_bytes(b"fake")
    with pytest.raises(ValueError, match="digest"):
        checked(TEXT)
    target = file.rename(tmp_path / "external")
    target.write_bytes(b"unit")
    file.symlink_to(target)
    with pytest.raises(ValueError, match="type"):
        checked(TEXT)
    with pytest.raises(ValueError):
        checked("../outside")


def test_ill_formed_vectors_and_images_fail_closed() -> None:
    for v in (
        np.zeros((1, DIM), np.float32),
        np.full((1, DIM), float("nan"), np.float32),
        np.ones((1, 2), np.float32),
    ):
        with pytest.raises(ValueError):
            normalize(v)
    with pytest.raises(ValueError, match="image"):
        resize([b"bad"])
    with pytest.raises(ValueError, match="invalid cosine"):
        similarity(np.ones(DIM, np.float32), np.ones(DIM, np.float32))
    with pytest.raises(ValueError):
        canonical("!" * 1001)
    with pytest.raises(ValueError):
        canonical("! \t ")


def test_cache_binding_failure_reservation_and_modality(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def synthetic(self: Encoder, raw: bytes) -> Vector:
        if raw == b"fail":
            raise RuntimeError("inference failed")
        return normalize(np.ones((1, DIM), np.float32))

    monkeypatch.setattr(Encoder, "_infer", synthetic)
    worker = Encoder(TEXT, run=True, limit=1, root=tmp_path)
    v = worker.embed("ADD.   Water")
    assert worker.new == 1
    with pytest.raises(ValueError, match="budget"):
        worker.embed("other")
    replay = Encoder(TEXT, run=False, limit=3, root=tmp_path)
    assert np.array_equal(replay.embed("add water"), v) and replay.new == 0
    with pytest.raises(ValueError, match="missing"):
        replay.embed("new")
    with pytest.raises(ValueError, match="modality"):
        Encoder(VISION, run=True, limit=1, root=tmp_path).embed("other")
    cache = next(tmp_path.glob("*.json"))
    cache.write_bytes(cache.read_bytes().replace(b'"raw":', b'"untrusted":'))
    with pytest.raises(ValueError):
        replay.embed("add water")
    with pytest.raises(RuntimeError):
        Encoder(TEXT, run=True, limit=1, root=tmp_path).embed("fail")
    with pytest.raises(FileExistsError):
        Encoder(TEXT, run=True, limit=1, root=tmp_path).embed("fail")


def test_focus_stops_before_neighbor_and_rejects_displaced_event() -> None:
    event = Event(
        word=0, line=0, begin=0, finish=3, term="Add", at_ms=0, end_ms=125, qualified=False
    )
    w = Window(word=0, start_ms=0, stop_ms=750, times=scores().times, outside_line=())
    op = Operation(event=event, scope="mention", window=w)
    assert focus("Add a little water and stir.", op) == "a cooking video showing Add a little water"
    with pytest.raises(ValueError):
        focus("Pour the milk.", op)


def test_clock_ties_and_semantic_boundaries() -> None:
    s = scores()
    pick = Pick(cell="A1", feature="stream")
    r = rank(s, 125, 500, pick)
    assert r["word"].slots == (0,) and r["whole"].slots == (0,)
    assert r["hybrid"].slots == (2,) and r["agree"].slots == ()
    assert r["confirm"].detail == r["margin"].detail == "stream"
    assert r["line_pair"].slots == r["action_pair"].slots == (0, 2)
    assert r["model_pair"].slots == (0, 1)
    s2 = s.model_copy(update=dict(action=(1, 0, 10000, 0, 0, 0)))
    assert rank(s2, 125, 500, pick)["hybrid"].slots == (0,)
    assert rank(s, 125, 0, pick)["hybrid"].slots == (0,)
    p = rank(s, 500, 500, Pick(cell="none", feature="unknown"))
    assert not p["hybrid"].slots and not p["describe"].slots
    assert all(len(set(p[k].slots)) == 2 for k in PAIRS)
    with pytest.raises(ValueError):
        Probe((-1,))
    with pytest.raises(ValueError):
        Probe((0, 0))
    with pytest.raises(ValueError):
        Probe((), "stream")
    with pytest.raises(ValueError):
        Scores.model_validate(s.model_dump() | dict(times=(0,) * 6))


def test_one_frame_must_be_both_exact_and_relevant() -> None:
    ref = Annotation(
        quote="Stir",
        start=0,
        end=400,
        visible="clear",
        targets=((0, 125),),
        measures=(),
        unknown=False,
    )
    codes = ["-", "t+", "-", "-", "-", "-"]
    pair = assess(Probe((0, 1)), ref, scores(), codes, dict(t="tool"))
    assert {"near", "exact", "relevant"} <= set(pair["hits"]) and "joint" not in pair["hits"]
    single = assess(Probe((1,), "tool"), ref, scores(), codes, dict(t="tool"))
    assert "supported" in single["hits"] and "useful" not in single["hits"]
    hidden = ref.model_copy(update=dict(targets=(), visible="none"))
    assert "hidden_selected" in assess(Probe((1,)), hidden, scores(), codes, {})["hits"]
    assert "hidden_abstained" not in assess(Probe(()), None, scores(), codes, {})["hits"]


def test_a_total_gain_cannot_mask_a_case_loss() -> None:
    totals = {arm: Counter(proposed=43, views=86, joint=12) for arm in PAIRS}
    totals["model"] = Counter()
    totals["action_pair"]["joint"] += 2
    arms = {arm: {"hits": ["joint"] if arm == "line_pair" else []} for arm in PAIRS}
    sources = {"dev": {"cases": [{"word": 1, "arms": arms}]}}
    result = decision("action_pair", sources, totals)
    assert result["checks"]["improves"] and not result["accepted"]
    assert result["changes"]["line_pair"]["joint"]["lost"] == [["dev", 1]]
