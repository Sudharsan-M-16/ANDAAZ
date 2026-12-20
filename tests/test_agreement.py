"""Recognizer agreement never adds an unsupported word to a CTC transcript."""

import math
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path

import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.agreement_decode import choose, combine, paths
    from scripts.product.ctc_worker import BLANK


def test_nbest_matches_all_short_paths_including_repeats() -> None:
    for length in range(1, 6):
        frames = [[(1, math.log(0.3)), (2, math.log(0.5)), (BLANK, math.log(0.2))]] * length
        expected: defaultdict[tuple[int, ...], float] = defaultdict(float)
        for stream in product(*frames):
            ids = tuple(
                t
                for i, (t, _) in enumerate(stream)
                if t != BLANK and (i == 0 or t != stream[i - 1][0])
            )
            expected[ids] += math.exp(sum(p for _, p in stream))
        actual = {k: math.exp(v) for k, v in paths(frames).items()}
        assert actual == pytest.approx(dict(expected))
        assert sum(actual.values()) == pytest.approx(1.0)


def test_several_tokenizations_contribute_to_same_sentence() -> None:
    vocab = ["▁hello", "▁Hi", "▁hi", "▁there"] + ["x"] * (BLANK - 4)
    result = combine({(1, 3): math.log(0.35), (2, 3): math.log(0.25), (0,): math.log(0.4)}, vocab)
    assert set(result) == {"hi there", "hello"}
    assert math.exp(result["hi there"]) == pytest.approx(0.6)


def test_uncertain_competitor_may_win_but_teacher_text_never_enters_search() -> None:
    values = {"add rice": -0.6, "add ice": -0.7}
    picks = choose(values, "add ice!")
    assert picks["wide"] == "add rice"
    assert picks["agreement"] == picks["risk_agreement"] == "add ice"
    assert picks["risk"] == "add rice"
    assert set(choose(values, "an unrelated word").values()) <= values.keys()
    assert set(choose({"add rice": -0.05, "add ice": -8.9}, "add ice").values()) == {"add rice"}


def test_word_consensus_can_choose_something_other_than_the_best_complete_path() -> None:
    values = {
        s: math.log(p)
        for s, p in [("heat the pan", 0.37), ("heat some oil", 0.33), ("heat hot oil", 0.30)]
    }
    assert choose(values, "heat some oil")["wide"] == "heat the pan"
    assert choose(values, "heat some oil")["risk"] == "heat some oil"


def test_hidden_and_casefolded_speech_cannot_invent_a_candidate() -> None:
    assert set(choose({"": -2.0}, "some milk").values()) == {""}
    assert choose({"மா": -0.1, "மீ": -0.2}, "மீ")["agreement"] == "மீ"
    assert choose({"a": -20.0, "b": -20.0}, "") == choose({"b": 0.0, "a": 0.0}, "")


@pytest.mark.parametrize(
    "bad", [{}, {"t": float("inf")}, {"a": float("nan")}, {"b": float("-inf")}]
)
def test_invalid_weights_refused(bad: dict[str, float]) -> None:
    with pytest.raises(ValueError):
        choose(bad, "x")


@pytest.mark.parametrize(
    "field",
    [
        "prediction_sha256",
        "reference_sha256",
        "receipt_sha256",
        "language",
        "audio_sha256",
        "duration_ms",
        "file_sha256",
        "word_edits",
        "codepoint_edits",
        "error",
    ],
)
def test_control_evidence_must_be_exact(field: str) -> None:
    from scripts.product.agreement import verify
    from scripts.product.language import differences

    from andaaz.proof import sha

    identity: dict[str, object] = dict(
        language="hi",
        audio_sha256="0" * 64,
        duration_ms=41,
        file_sha256="1" * 64,
        receipt_sha256="2" * 64,
    )
    row = dict(
        **identity,
        reference_sha256=sha("first"),
        prediction_sha256=sha("next"),
        error=None,
        **differences("first", "next"),
    )
    verify(row, identity, "first", "next")
    with pytest.raises(ValueError, match="control"):
        verify(row | {field: "changed"}, identity, "first", "next")


def test_no_implicit_run_without_registration() -> None:
    from scripts.product.agreement import main

    with pytest.raises(ValueError, match="phase"):
        main("run-model")
