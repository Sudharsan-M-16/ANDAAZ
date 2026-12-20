"""V1 job and run interchange. No recording, consent or service required."""

import hashlib
import json
from typing import Any
from uuid import uuid4

import pytest

from andaaz.v1 import parse
from andaaz.v1_run import Consent, Job, Manifest, Result, Trace, validate_run

JOB = "j" + "7" * 32
RUN = str(uuid4())
SRC = "a" * 64
PROXY = "b" * 64
CONFIG = "c" * 64
PROMPT = "e" * 64
KEY = f"private/{JOB}/{RUN}/transcript.json"
RAW = b'{"synthetic":true}'
type Fields = dict[str, Any]


def consent() -> Fields:
    return dict(
        consent_ref="synthetic",
        adult_confirmed=True,
        local_processing=True,
        cloud_processing=False,
        cloud_region=None,
        cloud_provider=None,
        public_site=False,
        competition_video=False,
        face_allowed=False,
        voice_allowed=False,
        approved_asset_sha256=[SRC],
        recorded_at="2026-12-20T12:30:00+05:30",
        withdrawn=False,
    )


def asset() -> Fields:
    return dict(
        asset_id="text",
        key=KEY,
        sha256=hashlib.sha256(RAW).hexdigest(),
        bytes=len(RAW),
        content_type="application/json",
    )


def job() -> Fields:
    return dict(
        schema_version="1.0",
        job_id=JOB,
        current_run_id=RUN,
        title="Unpublished",
        source_sha256=SRC,
        proxy_sha256=PROXY,
        duration_ms=32000,
        config_hash=CONFIG,
        pipeline_version="version1",
        status="READY",
        revision=2,
        error_code=None,
        consent_ref="synthetic",
    )


def manifest() -> Fields:
    return dict(
        schema_version="1.0",
        job_id=JOB,
        run_id=RUN,
        source_sha256=SRC,
        proxy_sha256=PROXY,
        duration_ms=32000,
        config_hash=CONFIG,
        prompt_hash=PROMPT,
        pipeline_version="version1",
        consent_ref="synthetic",
        assets=[asset()],
        cue_ids=[],
    )


def call() -> Fields:
    return dict(
        cue_id="c01",
        slot=1,
        status="SUCCESS",
        input_tokens=80,
        output_tokens=12,
        latency_ms=240,
        cost_reserved_microusd=0,
        error_code=None,
    )


def trace() -> Fields:
    return dict(
        schema_version="1.0",
        run_id=RUN,
        provider="local-vlm",
        route="C",
        model_id="synthetic",
        model_revision=None,
        region=None,
        config_hash=CONFIG,
        prompt_hash=PROMPT,
        git_sha="c" * 40,
        stage_times_ms={"prepare": 500, "validate": 3},
        calls=[],
        cost_estimate_microusd=0,
        cost_basis="local only",
        cached=False,
        abstentions=0,
        validation_failures=0,
    )


def result() -> Fields:
    return dict(
        schema_version="1.0",
        job_id=JOB,
        run_id=RUN,
        pipeline_version="version1",
        source=dict(
            sha256=SRC,
            proxy_sha256=PROXY,
            duration_ms=32000,
            language="hi",
            transcript_source="HUMAN",
        ),
        recipe=dict(title="Unpublished", ingredients_mentioned=[], cue_cards=[]),
        rejections=[],
        stats=dict(
            cue_count=0, unknown_count=0, abstentions=0, validation_failures=0, truncated_cues=0
        ),
        trace=trace(),
        assets=[asset()],
    )


def encoded(data: object) -> bytes:
    return json.dumps(data).encode()


@pytest.mark.parametrize(
    ("kind", "data"),
    [
        ("consent", consent()),
        ("job", job()),
        ("manifest", manifest()),
        ("trace", trace()),
        ("result", result()),
    ],
)
def test_required_fields_complete_round_trip_and_duplicate_rejection(
    kind: str, data: Fields
) -> None:
    assert parse(kind, encoded(data)).model_dump(mode="json") == data
    raw = encoded(data)
    duplicate = raw[:-1] + b"," + raw[1:]
    for invalid in (
        duplicate,
        raw + b"{}",
        encoded(data | {"secret": "not for display"}),
        b'{"a":Infinity}',
    ):
        with pytest.raises(ValueError, match=r"^invalid v1 document$"):
            parse(kind, invalid)
    for key in data:
        with pytest.raises(ValueError):
            parse(kind, encoded({k: v for k, v in data.items() if k != key}))


@pytest.mark.parametrize(
    "change",
    [
        {"adult_confirmed": 1},
        {"local_processing": "yes"},
        {"recorded_at": "2026-01-01T14:00:00"},
        {"cloud_processing": True},
        {"cloud_region": "elsewhere"},
        {"cloud_provider": "another"},
        {"approved_asset_sha256": [SRC, SRC]},
        {"recorded_at": "1234567891"},
    ],
)
def test_ambiguous_consent_rejected(change: Fields) -> None:
    with pytest.raises(ValueError):
        parse("consent", encoded(consent() | change))


@pytest.mark.parametrize(
    "change",
    [
        {"withdrawn": True},
        {"local_processing": False},
        {"adult_confirmed": False},
        {"approved_asset_sha256": []},
        {"consent_ref": "other"},
    ],
)
def test_structural_consent_alone_is_insufficient(change: Fields) -> None:
    scoped = Consent.model_validate_json(encoded(consent() | change))
    with pytest.raises(ValueError):
        scoped.require_local("synthetic", SRC)


@pytest.mark.parametrize(
    "change",
    [
        {"job_id": "not-a-job"},
        {"status": "unknown"},
        {"status": "FAILED"},
        {"error_code": "FAILED"},
        {"proxy_sha256": None},
        {"duration_ms": 0},
        {"revision": False},
        {"current_run_id": "not-a-uuid"},
    ],
)
def test_job_state(change: Fields) -> None:
    with pytest.raises(ValueError):
        parse("job", encoded(job() | change))


@pytest.mark.parametrize(
    "suffix",
    [
        "../file",
        "one//two",
        "/etc/hosts",
        "a/..",
        "a/.",
        "file?foo",
        "a#b",
        "a%20b",
        "a\\b",
        "https://example",
        "",
    ],
)
def test_asset_prefix(suffix: str) -> None:
    for kind, doc in (("result", result()), ("manifest", manifest())):
        with pytest.raises(ValueError):
            parse(
                kind,
                encoded(doc | {"assets": [asset() | {"key": f"private/{JOB}/{RUN}/" + suffix}]}),
            )


@pytest.mark.parametrize(
    "change",
    [
        {"assets": [asset(), asset()]},
        {"assets": [asset() | {"key": "public/recipe.mov"}]},
        {"assets": [asset() | {"bytes": 0}]},
        {"run_id": str(uuid4())},
        {"cue_ids": ["c01", "c01"]},
        {"cue_ids": ["c13"]},
    ],
)
def test_asset_inventory(change: Fields) -> None:
    with pytest.raises(ValueError):
        parse("manifest", encoded(manifest() | change))


@pytest.mark.parametrize(
    "change",
    [
        {"calls": [call(), call()]},
        {"calls": [call() | {"slot": 2}]},
        {"calls": [call(), call() | {"slot": 2}]},
        {"calls": [call() | {"status": "REPAIR"}]},
        {"calls": [call() | {"latency_ms": -1}]},
        {"calls": [call() | {"status": "UNKNOWN_TIMEOUT"}]},
        {"calls": [call() | {"output_tokens": True}]},
        {"region": "us-east-1"},
        {"route": "A"},
        {"git_sha": "main"},
        {"stage_times_ms": {"a": -1}},
        {"cost_estimate_microusd": 3},
    ],
)
def test_impossible_call_history(change: Fields) -> None:
    with pytest.raises(ValueError):
        parse("trace", encoded(trace() | change))


def test_repair_has_an_explicit_predecessor() -> None:
    failed = call() | {"status": "FAILED", "error_code": "V03"}
    repair = call() | {"slot": 2, "status": "REPAIR"}
    assert isinstance(parse("trace", encoded(trace() | {"calls": [failed, repair]})), Trace)
    for issue in ("UNKNOWN_TIMEOUT", "SUCCESS"):
        with pytest.raises(ValueError):
            parse("trace", encoded(trace() | {"calls": [failed | {"status": issue}, repair]}))
    for code in ("ACCESS_DENIED", "DENIED", "PROVIDER_ERROR", "TIMEOUT", "untrusted prose"):
        with pytest.raises(ValueError):
            parse("trace", encoded(trace() | {"calls": [failed | {"error_code": code}, repair]}))
    assert isinstance(
        parse(
            "trace",
            encoded(
                trace() | {"calls": [failed | {"error_code": "THROTTLED"}, call() | {"slot": 2}]}
            ),
        ),
        Trace,
    )


@pytest.mark.parametrize(
    "change",
    [
        {"trace": trace() | {"run_id": str(uuid4())}},
        {"trace": trace() | {"abstentions": 1}},
        {"trace": trace() | {"calls": [call()]}},
        {"stats": result()["stats"] | {"cue_count": 1}},
        {"stats": result()["stats"] | {"unknown_count": 1}},
        {
            "recipe": result()["recipe"]
            | {
                "ingredients_mentioned": [
                    {"name": "salt", "amounts": [], "amount_status": "STATED"}
                ]
            }
        },
    ],
)
def test_result_stats_and_refs(change: Fields) -> None:
    with pytest.raises(ValueError):
        parse("result", encoded(result() | change))


def test_join_requires_same_run_and_actual_asset_bytes() -> None:
    j = Job.model_validate_json(encoded(job()))
    index = Manifest.model_validate_json(encoded(manifest()))
    r = Result.model_validate_json(encoded(result()))
    consent_record = Consent.model_validate_json(encoded(consent()))
    consent_record.require_local(j.consent_ref, j.source_sha256)
    validate_run(j, index, r, {KEY: RAW})
    for content in ({}, {KEY: RAW + b" "}, {KEY: b"!" * len(RAW)}, {KEY: RAW, "foreign": RAW}):
        with pytest.raises(ValueError):
            validate_run(j, index, r, content)
    for wrong in (
        {"title": "Different"},
        {"current_run_id": uuid4()},
        {"config_hash": PROMPT},
        {"status": "ALIGNING"},
        {"consent_ref": "other"},
        {"source_sha256": PROXY},
    ):
        with pytest.raises(ValueError):
            validate_run(j.model_copy(update=wrong), index, r, {KEY: RAW})
    for wrong in ({"cue_ids": ("c01",)}, {"prompt_hash": CONFIG}):
        with pytest.raises(ValueError):
            validate_run(j, index.model_copy(update=wrong), r, {KEY: RAW})


def review_request() -> Fields:
    return dict(
        operation="CONFIRM_AMOUNT",
        cue_id="c01",
        ingredient="ghee",
        value="1.5",
        unit="spoon",
        expected_revision=0,
        reason="Synthetic owner test",
        idempotency_key=str(uuid4()),
    )


def undecided() -> bytes:
    source = result()
    source["recipe"]["cue_cards"] = [
        dict(
            cue_id="c01",
            order=1,
            category="DEICTIC_QUANTITY",
            original_quote="A little ghee",
            transcript_source="HUMAN",
            language="hi",
            start_ms=200,
            end_ms=800,
            instruction_text="A little ghee",
            translation=None,
            support="UNKNOWN",
            selected_frame_id=None,
            observable_state=None,
            visibility=None,
            gesture_shown=None,
            candidate_frame_ids=[],
            unknowns=[dict(reason="NOT_STATED", detail="Quantity unclear")],
            explicit_amounts=[],
            review_state="NONE",
            evidence_refs=[dict(type="TRANSCRIPT_SPAN", id="s01:0-13")],
            provider=None,
            validation=dict(passed=True, failures=[]),
            selected_timestamp_ms=None,
            selection_reason=None,
        )
    ]
    source["stats"].update(cue_count=1, unknown_count=1)
    return encoded(source)


def correction() -> Fields:
    return dict(
        correction_id=str(uuid4()),
        job_id=JOB,
        run_id=RUN,
        result_sha256=hashlib.sha256(undecided()).hexdigest(),
        request=review_request(),
        resulting_revision=1,
        actor_label="owner",
        created_at="2026-12-20T09:00:00Z",
    )


@pytest.mark.parametrize("kind", ["review_request", "correction"])
def test_owner_format_and_required_fields(kind: str) -> None:
    data = review_request() if kind == "review_request" else correction()
    assert parse(kind, encoded(data)).model_dump(mode="json") == data
    for key in data:
        with pytest.raises(ValueError):
            parse(kind, encoded({k: v for k, v in data.items() if k != key}))
    with pytest.raises(ValueError):
        parse(kind, encoded({**data, "email": "private"}))


@pytest.mark.parametrize(
    "change",
    [
        {"operation": "LEAVE_UNKNOWN"},
        {"operation": "APPROVE"},
        {"value": None},
        {"unit": None},
        {"ingredient": None},
        {"value": "0.0"},
        {"value": ".5"},
        {"value": "01"},
        {"value": "0.0000001"},
        {"value": 1.5},
        {"unit": " "},
        {"reason": " "},
        {"cue_id": "c13"},
        {"expected_revision": False},
        {"expected_revision": -1},
        {"idempotency_key": "not-a-uuid"},
    ],
)
def test_incoherent_owner_request(change: Fields) -> None:
    with pytest.raises(ValueError):
        parse("review_request", encoded({**review_request(), **change}))


@pytest.mark.parametrize(
    "change",
    [
        {"correction_id": "none"},
        {"actor_label": ""},
        {"created_at": "2026-12-17T00:01:00"},
        {"created_at": 12},
        {"result_sha256": "invalid"},
        {"resulting_revision": 2},
    ],
)
def test_unbound_correction(change: Fields) -> None:
    with pytest.raises(ValueError):
        parse("correction", encoded({**correction(), **change}))


def test_audit_is_bound_to_original_result_and_owner_revision() -> None:
    from andaaz.v1_review import Correction, audit

    data = correction()
    first = Correction.model_validate_json(encoded(data))
    assert audit(undecided(), (first,)) == (first,)
    assert audit(undecided(), (first, first)) == (first,)
    measure = first.measurement()
    assert measure is not None and measure.correction_id == first.correction_id
    assert measure.source_type == "USER_CONFIRMED" and measure.source_span_id is None
    leave = review_request()
    leave.update(
        operation="LEAVE_UNKNOWN", expected_revision=1, ingredient=None, value=None, unit=None
    )
    second = Correction.model_validate_json(
        encoded({**correction(), "request": leave, "resulting_revision": 2})
    )
    assert audit(undecided(), (first, second)) == (first, second) and second.measurement() is None
    for rows in [
        (second,),
        (first, first.model_copy(update={"correction_id": uuid4()})),
        (first, second.model_copy(update={"correction_id": first.correction_id})),
        (first.model_copy(update={"run_id": uuid4()}),),
        (first.model_copy(update={"job_id": "j" + "e" * 32}),),
    ]:
        with pytest.raises(ValueError):
            audit(undecided(), rows)
    with pytest.raises(ValueError):
        audit(undecided() + b" ", (first,))
    for invalid in ({"cue_id": "c02"}, {"ingredient": "salt"}, {"unit": "guessed"}):
        bad = Correction.model_validate_json(
            encoded({**data, "request": {**data["request"], **invalid}})
        )
        with pytest.raises(ValueError):
            audit(undecided(), (bad,))
