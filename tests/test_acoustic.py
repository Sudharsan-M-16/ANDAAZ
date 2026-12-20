"""Synthetic boundaries and scoring checks. No external assets in CI."""

import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from andaaz.sound import RATE, SPAN, STEP, Profile, Tensor, analyze, open_model, window_count

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product import acoustic_assets as files
    from scripts.product.acoustic_corpus import TAGS, Clip
    from scripts.product.acoustic_score import decisions, neighbors, report


class Fixture:
    def __init__(self, scores: Tensor, hidden: Tensor) -> None:
        self.scores = scores
        self.hidden = hidden

    def run(self, names: list[str], values: dict[str, Tensor]) -> list[Tensor]:
        assert names == ["output_0", "output_1"]
        assert values["waveform"].dtype == np.float32
        assert values["waveform"][0] == -1 and values["waveform"][-1] < 1
        return [self.scores, self.hidden]


@pytest.mark.parametrize(
    ("samples", "count"),
    [(1, 1), (SPAN, 1), (SPAN + 1, 2), (SPAN + STEP, 2), (SPAN + STEP + 1, 3), (RATE * 180, 374)],
)
def test_exact_clock_and_no_padding_as_evidence(samples: int, count: int) -> None:
    assert window_count(samples) == count
    scores = np.zeros((count, 521), dtype=np.float32)
    scores[:, 360] = 0.125
    scores[-1, 450] = 0.875
    f = Fixture(scores, np.ones((count, 1024), dtype=np.float32))
    p = analyze(f, b"\x00\x80" * samples)
    assert p.peak(0) == (125000, 0, min(samples, SPAN))
    assert p.peak(2) == (875000, STEP * (count - 1), samples)
    assert p.embedding == (31250,) * 1024
    with pytest.raises(ValueError):
        p.peak(-1)
    with pytest.raises(ValidationError):
        Profile.model_validate(p.model_dump() | {"samples": (count + 1) * SPAN})


def test_model_boundary_rejects_incomplete_unbounded_and_bad_types() -> None:
    with pytest.raises(ValueError):
        open_model(b"not a model")
    f = Fixture(np.zeros((1, 521), dtype=np.float32), np.ones((1, 1024), dtype=np.float32))
    for bad in (b"", b"\x00", bytes(RATE * 361)):
        with pytest.raises(ValueError):
            analyze(f, bad)
    pcm = b"\x00\x80" * SPAN
    for bad_score in (np.nan, np.inf, -0.01, 1.001):
        f.scores[0, 8] = bad_score
        with pytest.raises(ValueError):
            analyze(f, pcm)
    f.scores[0, 8] = 0.0
    for bad in (
        np.zeros((1, 1024), np.float32),
        np.ones((2, 1024), np.float32),
        np.full((1, 1024), np.nan, np.float32),
    ):
        f.hidden = bad
        with pytest.raises(ValueError):
            analyze(f, pcm)


def test_unreviewed_model_and_blob_refused() -> None:
    info: dict[str, Any] = {
        "securityRepoStatus": {"scansDone": True, "filesWithIssues": []},
        "siblings": [
            {
                "rfilename": files.MODEL,
                "size": files.ASSETS[files.MODEL][0],
                "lfs": {"sha256": files.ASSETS[files.MODEL][1]},
            },
            {"rfilename": files.LABELS, "blobId": "9c07d818a6fba1a31c2950732c2fe49a16687c5a"},
            {"rfilename": ".gitattributes"},
            {"rfilename": "README.md"},
        ],
    }
    files.check_model(info)
    for update in ({"scansDone": False}, {"filesWithIssues": ["file"]}):
        with pytest.raises(ValueError):
            files.check_model(info | {"securityRepoStatus": info["securityRepoStatus"] | update})
    info["siblings"][0]["size"] += 1
    with pytest.raises(ValueError):
        files.check_model(info)


def test_policies_compare_the_same_cutoffs_and_refuse_bad_scores() -> None:
    x = decisions((499999, 500000, 100000, 510000, 1), (2, 3, 4))
    assert x == dict(
        none=(False, False, False),
        direct=(False, True, False),
        sensitive=(True, True, True),
        related=(True, True, False),
        neighbors=(False, True, True),
        agreement=(True, True, False),
        union=(False, True, True),
    )
    with pytest.raises(ValueError):
        decisions((1, 2, 3, 4, 5), (1, 2, 6))


def test_no_self_vote_no_uploader_leak_and_no_denominator_inflation() -> None:
    clips = tuple(
        Clip(
            code=str(i + 1),
            group=g,
            nbytes=300,
            sha256=f"{i:064x}",
            split="train" if i % 2 else "val",
            positive=(TAGS[1],) if i < 4 else (),
            control=None if i < 4 else "Rain",
        )
        for i, g in enumerate((1, 1, 2, 2, 3, 4, 5, 6, 7))
    )
    scores = np.ones((9, 9), dtype=np.int64)
    scores[0, :4] = 99
    assert neighbors(clips, scores, 0) == [2, 4, 5, 6, 7]
    with pytest.raises(ValueError):
        neighbors(clips[:6], scores, 0)
    profiles = tuple(
        Profile(
            pcm=f"{i:064x}",
            samples=500,
            windows=((0, 800000 if 1 <= i <= 4 else 0, 0, 0, 0),),
            embedding=(31250,) * 1024,
        )
        for i in range(len(clips))
    )
    with pytest.raises(ValueError):
        report(clips, profiles[:-1] + profiles[:1])
    result = report(clips, profiles)
    observed = result["methods"]["direct"][TAGS[1]]
    assert observed["precision"] == [3, 4] and observed["recall"] == [3, 4]
    assert observed["controls"]["Rain"] == 1 and observed["positive_providers"] == 2
    assert not observed["eligible_for_new_study"]
    assert result["methods"]["none"][TAGS[1]]["precision"] is None
    assert result["methods"]["none"][TAGS[1]]["cluster_bootstrap"]["precision"]["defined"] == 0
    assert result["methods"]["agreement"][TAGS[1]]["lost_vs_direct"] == ["2", "3", "4"]
    for i, clip in enumerate(clips):
        assert all(
            clips[int(n) - 1].group != clips[i].group
            for n in result["cases"][clip.code]["neighbors"]
        )
