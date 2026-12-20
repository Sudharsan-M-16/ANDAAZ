"""Synthetic feature, path aggregation, registration and receipt checks. No model execution."""

import math
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path

import numpy as np
import pytest

from andaaz.cache import store

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.ctc_assets import FILES, REPO, REV, validate
    from scripts.product.ctc_decode import beam, decode, features, greedy, steps
    from scripts.product.ctc_trial import Turn, restored
    from scripts.product.ctc_worker import BLANK, shortlist


def test_repeated_sound_requires_intervening_blank() -> None:
    signal = [[(k, 0.0)] for k in (1, 1, BLANK, 1, 2, BLANK, 2, 2)]
    assert greedy(signal) == beam(signal) == (1, 1, 2, 2)
    assert greedy([]) == beam([]) == ()
    assert greedy([[(BLANK, 0.0), (1, 0.0)]]) == (1,)
    vocab = ["<unk>", "▁Hello", "▁world"] + ["x"] * (BLANK - 3)
    assert decode((1, 2), vocab) == "Hello world"
    with pytest.raises(ValueError):
        decode((BLANK,), vocab)


def test_beam_matches_exhaustive_path_merging() -> None:
    for values in product((0.2, 0.45, 0.8), repeat=4):
        frames = [[(BLANK, math.log(1 - x)), (5, math.log(x))] for x in values]
        exact: defaultdict[tuple[int, ...], float] = defaultdict(float)
        for path in product(*frames):
            prefix = tuple(
                k for i, (k, _) in enumerate(path) if k != BLANK and (not i or path[i - 1][0] != k)
            )
            exact[prefix] += math.exp(sum(score for _, score in path))
        assert math.isclose(exact[beam(frames)], max(exact.values()), abs_tol=1e-8)
    soft = [[(BLANK, math.log(0.55)), (6, math.log(0.45))]] * 2
    assert greedy(soft) == () and beam(soft) == (6,)


def test_feature_dimensions_and_normalization() -> None:
    rng = np.random.default_rng(125)
    audio = rng.uniform(-1, 1, 16000).astype(np.float32)
    copy = audio.copy()
    matrix = features(audio)
    assert np.array_equal(audio, copy)
    assert matrix.dtype == np.float32 and matrix.shape == (80, 101)
    assert np.allclose(matrix.mean(axis=1), 0, atol=0.0001)
    assert np.allclose(matrix.std(axis=1, ddof=1), 1, atol=0.0001)
    assert np.array_equal(matrix, features(audio))
    assert np.isfinite(features(np.zeros(1600, np.float32))).all()
    for invalid in (audio[:399], audio[None], audio * 4, np.full(400, np.nan, dtype=np.float32)):
        with pytest.raises(ValueError):
            features(invalid)


def test_scores_remain_bound_to_blank_and_expected_ids() -> None:
    data = np.full((1, 2, BLANK + 1), -12, dtype=np.float32)
    data[0, 0, 51] = -0.125
    data[0, 1, BLANK] = -0.5
    packed = shortlist(data)
    values = steps(packed)
    assert greedy(values) == (51,)
    assert [i for i, _ in values[0]] == [BLANK, 51, *range(7)]
    for blob in (b"", packed[:-1], bytes(len(packed))):
        with pytest.raises(ValueError):
            steps(blob)
    for invalid in (data[:, :, :20], data[:, :0, :], data * np.float32(np.nan)):
        with pytest.raises(ValueError):
            shortlist(invalid)


def test_registry_refuses_unreviewed_exports() -> None:
    files = [
        dict(rfilename=k, size=n, blobId=h, lfs=dict(sha256=h, size=n))
        for k, (n, h) in FILES.items()
    ]
    good = dict(
        id=REPO,
        sha=REV,
        cardData=dict(license="cc-by-4.0"),
        private=False,
        disabled=False,
        gated=False,
        securityRepoStatus=dict(scansDone=True, filesWithIssues=[]),
        siblings=files,
    )
    validate(good)
    for change in (
        dict(sha="x"),
        dict(gated=True),
        dict(cardData=dict(license="other")),
        dict(siblings=files * 2),
        dict(securityRepoStatus=dict(scansDone=False, filesWithIssues=[])),
    ):
        with pytest.raises(ValueError):
            validate(good | change)
    files[0]["size"] = 0
    with pytest.raises(ValueError):
        validate(good)


def test_unsettled_request_cannot_be_retried(tmp_path: Path) -> None:
    k = "a" * 64
    assert restored(tmp_path, k) is None
    marker = tmp_path / ("reserved-" + k)
    marker.write_text(k)
    with pytest.raises(ValueError, match="unsettled"):
        restored(tmp_path, k)
    row = Turn(key=k, features=k, data="", error="invalid", elapsed_ms=50, peak_kib=1)
    store(tmp_path / (k + ".json"), row.model_dump_json())
    assert restored(tmp_path, k) == row
    marker.write_text("b" * 64)
    with pytest.raises(ValueError, match="unbound"):
        restored(tmp_path, k)
