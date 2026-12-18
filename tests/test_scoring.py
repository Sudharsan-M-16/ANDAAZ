from typing import Literal

import pytest
from pydantic import ValidationError

from andaaz.evidence import Result
from andaaz.pipeline import SNAPSHOT
from andaaz.scoring import (
    Annotation,
    Claims,
    Identity,
    Prediction,
    Sheet,
    claims,
    error_ms,
    match,
    predictions,
    ratio,
    score,
)


def row(start: int, seen: bool = True) -> Annotation:
    return Annotation(
        quote="Mix for about a minute.",
        start=start,
        end=start + 5000,
        targets=((start + 3000, start + 3500),) if seen else (),
        visible="clear" if seen else "none",
        measures=("about a minute",),
        unknown=True,
    )


def output(
    start: int, outcome: Literal["visual", "abstain", "unavailable"] = "visual"
) -> Prediction:
    return Prediction(
        start=start,
        end=start + 5000,
        candidates=(start + 2000, start + 3000, start + 4000),
        selected=start + 3000 if outcome == "visual" else None,
        outcome=outcome,
        measured=claims("Mix for about a minute.", ("about a minute",)),
        text=claims("Mix for about a minute.", ("a minute", "two cups")),
    )


def test_match_is_one_to_one_and_excludes_misses() -> None:
    refs = (row(0), row(10000, False), row(20000, False), row(30000))
    found = (output(0), output(10000, "abstain"), output(29000, "unavailable"), output(50000))
    s = score(refs, found)
    assert s.cue_recall == s.cue_precision == ratio(3, 4)
    assert s.missed == s.unmatched == 1 and s.f1 == 0.75
    assert s.candidate_recall == ratio(2, 2)
    assert s.andaaz.correct_abstentions == ratio(1, 2)
    assert s.andaaz.precision == s.andaaz.timing_hits == ratio(1, 2)
    assert s.andaaz.median_error_ms == 0 and s.andaaz.provider_failures == 1
    assert s.nearest.median_error_ms == 1500 and s.nearest.precision == ratio(0, 4)
    assert s.nearest.within_2s == ratio(2, 2)
    assert s.text_only.precision is None and s.text_only.abstentions is None
    assert s.text_only.unquoted_measures == ratio(4, 8)
    assert s.text_only.unsupported_measures == ratio(8, 8)
    assert s.andaaz.reference_measures == ratio(3, 4)
    assert s.andaaz.unknown_recovery == ratio(3, 4)
    assert s.text_only.unknown_recovery == ratio(0, 4)
    assert match((row(0), row(200)), (output(230),)) == {1: 0}
    assert match((row(0),), (output(0), output(0))) == {0: 0}
    assert found[0].nearest == 2000


def test_failures_do_not_earn_abstention_and_empty_counts_are_undefined() -> None:
    p = output(0, "unavailable").model_copy(update={"text": None})
    s = score((row(0, False),), (p,))
    assert s.andaaz.correct_abstentions == ratio(0, 1)
    assert s.andaaz.precision is not None and s.andaaz.precision.value is None
    assert s.text_only.provider_failures == 1 and s.text_only.unknown_recovery.value == 0
    assert score((), ()).f1 is None
    assert score((row(0),), ()).cue_recall == ratio(0, 1)
    assert error_ms(3500, row(0)) == 1 and error_ms(3499, row(0)) == 0
    with pytest.raises(ValueError):
        ratio(1, 0)


def test_annotation_and_prediction_boundaries() -> None:
    ident = Identity(source="a" * 64, video="b" * 64, start=119000, end=239000)
    sheet = Sheet(manifest=ident, origin="provisional-ai", rows=(row(0), row(5000)))
    assert sheet == Sheet.model_validate_json(sheet.model_dump_json())
    for rows in ((row(116000),), (row(0), row(0)), (row(2000), row(0))):
        with pytest.raises(ValidationError):
            Sheet(manifest=ident, origin="human", rows=rows)
    for bad in (
        {"targets": ()},
        {"targets": ((5, 5),)},
        {"start": 5000},
        {"measures": ("two cups",)},
        {"unreviewed": 1},
    ):
        with pytest.raises(ValidationError):
            Annotation.model_validate({**row(0).model_dump(), **bad})
    for bad in ({"selected": 1}, {"outcome": "abstain"}, {"candidates": (3000, 5000)}):
        with pytest.raises(ValidationError):
            Prediction.model_validate({**output(0).model_dump(), **bad})
    with pytest.raises(ValidationError):
        Claims(count=0, unsupported=1, missing_amount=True, not_quoted=0, phrases=())


def test_development_snapshot_projects_all_predictions_without_using_holdout() -> None:
    r = Result.model_validate_json(SNAPSHOT.read_bytes())
    p = predictions(r, (None,) * len(r.moments))
    assert p[1].selected == 30750 and p[1].measured.count == 2
    assert p[4].outcome == "abstain" and sum(bool(x.selected) for x in p) == 6
    with pytest.raises(ValueError):
        predictions(r, ())
