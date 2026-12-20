"""Count-preserving evaluation exchange against synthetic summaries."""

import json
from typing import Any
from uuid import uuid4

import pytest

from andaaz.v1 import parse
from andaaz.v1_evaluation import Summary

type Fields = dict[str, Any]


def ratio(**overrides: object) -> Fields:
    return (
        dict(
            name="selected", numerator=3, denominator=4, value=0.75, unit="ratio", notes="synthetic"
        )
        | overrides
    )


def report(*metrics: Fields) -> Fields:
    return dict(
        schema_version="1.0",
        freeze_hash="f" * 64,
        dataset_version="test",
        git_sha="c" * 40,
        config_hash="a" * 64,
        systems=[
            dict(system="andaaz", run_ids=[str(uuid4())], model_id=None, metrics=list(metrics))
        ],
        limitations=["No real observations."],
    )


def load(body: Fields) -> Summary:
    doc = parse("eval_summary", json.dumps(body).encode())
    assert isinstance(doc, Summary)
    return doc


def test_round_trip_with_no_observations_and_misses() -> None:
    data = report(
        ratio(),
        ratio(name="not applicable", numerator=0, denominator=0, value=None),
        ratio(name="unknown", numerator=None, denominator=None, value=None),
        ratio(name="failures", numerator=None, denominator=None, unit="count", value=2),
        ratio(name="latency", numerator=None, denominator=None, unit="ms", value=123.4),
    )
    doc = load(data)
    assert doc.model_dump(mode="json") == data
    doc.verify("f" * 64, "a" * 64)
    with pytest.raises(ValueError):
        doc.verify("e" * 64, "a" * 64)
    with pytest.raises(ValueError):
        doc.verify("f" * 64, "b" * 64)
    assert (
        load(report(ratio(numerator=5, denominator=4, value=1.25))).systems[0].metrics[0].value
        == 1.25
    )


@pytest.mark.parametrize(
    "invalid",
    [
        dict(value=0.76),
        dict(numerator=True),
        dict(denominator=None),
        dict(value=float("nan")),
        dict(value=-1),
        dict(value=None),
        dict(unit="percentage"),
        dict(name=""),
        dict(value=0, numerator=0, denominator=0),
        dict(denominator=0, value=None),
        dict(value="0.75"),
        dict(numerator=None, denominator=None),
        dict(denominator=-1),
        dict(denominator=10**320),
        dict(denominator=2**54, numerator=2**54 - 1, value=1),
        dict(denominator=10**13, numerator=10**13 - 1, value=1),
        dict(denominator=None, numerator=None, unit="count", value=2**53),
        dict(extra="unknown"),
        dict(unit="count", value=0.75, numerator=None, denominator=None),
        dict(unit="microusd", value=1.5, numerator=None, denominator=None),
    ],
)
def test_cannot_change_the_denominator_or_claim_zero_when_undefined(invalid: Fields) -> None:
    with pytest.raises(ValueError):
        load(report(ratio(**invalid)))


def test_systems_and_metrics_are_unique_and_scoped() -> None:
    data = report(ratio(), ratio())
    with pytest.raises(ValueError):
        load(data)
    body = report(ratio())
    for key in body:
        with pytest.raises(ValueError):
            load({k: v for k, v in body.items() if k != key})
    system = body["systems"][0]
    for variation in (
        [system, system],
        [{**system, "system": "unaudited"}],
        [{**system, "run_ids": system["run_ids"] * 2}],
        [{**system, "run_ids": [str(uuid4()) for _ in range(26)]}],
    ):
        with pytest.raises(ValueError):
            load({**body, "systems": variation})
