"""Paired scoring, language scope and model selection."""

import sys
from pathlib import Path

import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.language import SpeechStudy, differences
    from scripts.product.transfer import bounds, engine, material, summarize


def test_estimate_includes_misses_and_empty_predictions() -> None:
    sample = [
        dict(error=error, elapsed_ms=500, duration_ms=1300, **differences("a b c", pred))
        for error, pred in [(None, "a b c"), (None, "a b"), ("RuntimeError", "")]
    ]
    result = summarize(sample)
    assert result["words"] == 9 and result["word_edits"] == 4
    assert result["cases"] == 3 and result["errors"] == result["empty"] == 1
    assert result["exact"] == 1
    assert result["wer95"] == [0, 1]
    assert result["duration_ms"] == 3900 and result["elapsed_ms"] == 1500
    with pytest.raises(ValueError):
        bounds([])


def test_indic_spacing_and_edits() -> None:
    counts = differences("मिर्च, नमक डालें।", "मिर्च डालें")
    assert counts["word_edits"] == 1 and counts["words"] == 3
    assert counts["codepoint_edits"] == 3


def test_no_unregistered_source_or_model() -> None:
    with pytest.raises(KeyError):
        material("not-a-partition")
    with pytest.raises(ValueError, match="unregistered"):
        engine("other", offline=False)
    with pytest.raises(ValueError, match="conflicting"):
        SpeechStudy(True, english=True, large=True)
