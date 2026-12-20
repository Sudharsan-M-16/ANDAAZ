"""Synthetic recordist separation. No model downloads or empirical claims."""

import sys
from pathlib import Path

import numpy as np
import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.sound_linear import estimate

X = np.asarray([[1.0, 0.0], [0.2, 0.8], [0.5, 0.5], [0.0, 1.0], [0.5, 0.1]], dtype=np.float64)
Y = np.asarray([[0.0, 1.0], [1.0, 1.0], [1.0, 0.0], [0.0, 1.0], [0.0, 0.0]], dtype=np.float64)
GROUPS = (1, 1, 2, 3, 4)


@pytest.mark.parametrize("power", [1, 2])
def test_excludes_all_rows_of_provider_and_keeps_weight(power: int) -> None:
    gram = (X @ X.T) ** power
    prior = estimate(gram, Y, GROUPS)
    changed = Y.copy()
    changed[:2] = 1 - changed[:2]
    np.testing.assert_array_equal(estimate(gram, changed, GROUPS)[:2], prior[:2])
    extra = [0, 1, 2, 3, 4, 3, 3]
    cloned = estimate(gram[np.ix_(extra, extra)], Y[extra], (*GROUPS, 3, 3))
    np.testing.assert_allclose(cloned[:5], prior, atol=1e-12)


def test_reordering_and_constant_intercept() -> None:
    gram = X @ X.T
    a = estimate(gram, Y, GROUPS)
    np.testing.assert_allclose(
        estimate(gram[::-1, ::-1], Y[::-1, ::-1], GROUPS[::-1]), a[::-1, ::-1], atol=1e-12
    )
    np.testing.assert_allclose(estimate(gram, np.ones_like(Y), GROUPS), np.ones_like(Y), atol=1e-12)
    with pytest.raises(ValueError):
        estimate(gram, Y, (1,) * len(Y))
    with pytest.raises(ValueError):
        estimate(gram, Y[:2], GROUPS)
