"""Strict text controls and untrusted proposals bound to synthetic transcript code points."""

import json
from typing import Any
from uuid import uuid4

import pytest

from andaaz.v1 import Segment, Transcript, parse
from andaaz.v1_arrays import Baseline, Proposals

type Fields = dict[str, Any]
ZERO = dict(cue_id="c01", instruction_text="A little ghee.", amounts=[], unknown=True)
MEASURE = dict(
    cue_id="c02",
    instruction_text="Two spoons of ghee.",
    amounts=[dict(ingredient="ghee", value="2", unit="spoon")],
    unknown=False,
)
SUGGESTION = dict(segment_id="s01", char_start=2, char_end=6, category="STATE")


def raw(data: object) -> bytes:
    return json.dumps(data, ensure_ascii=False).encode()


def speech(n: int = 1) -> Transcript:
    return Transcript(
        schema_version="1.0",
        source="HUMAN",
        proxy_sha256="7" * 64,
        duration_ms=120000,
        language="ta-en",
        model_id=None,
        model_revision=None,
        compute_type=None,
        runtime_ms=0,
        segments=tuple(
            Segment(
                segment_id=f"s{i + 1:02d}",
                start_ms=i * 4000,
                end_ms=i * 4000 + 2200,
                text="🥄 turn நெய். Wait for bubbles.",
                words=(),
                avg_logprob=None,
                no_speech_prob=None,
            )
            for i in range(n)
        ),
    )


@pytest.mark.parametrize(("kind", "item"), [("baseline_text", ZERO), ("cue_proposal", SUGGESTION)])
def test_unwrapped_list_contract(kind: str, item: Fields) -> None:
    for data in ([], [item]):
        assert parse(kind, raw(data)).model_dump(mode="json") == data
    for invalid in (item, {"root": [item]}, [None], [item, item], [{**item, "extra": 1}]):
        with pytest.raises(ValueError):
            parse(kind, raw(invalid))
    for key in item:
        with pytest.raises(ValueError):
            parse(kind, raw([{k: v for k, v in item.items() if k != key}]))


def test_control_binds_the_same_cues_and_never_becomes_a_recipe() -> None:
    doc = parse("baseline_text", raw([ZERO, MEASURE]))
    assert isinstance(doc, Baseline)
    doc.verify(("c01", "c02"))
    for ids in (("c01",), ("c02", "c01"), ("c02", "c03")):
        with pytest.raises(ValueError):
            doc.verify(ids)


@pytest.mark.parametrize(
    "change",
    [
        {"cue_id": "c13"},
        {"unknown": 1},
        {"unknown": True},
        {"amounts": []},
        {"amounts": [{"ingredient": "ghee", "value": "-1", "unit": "gram"}]},
        {"amounts": MEASURE["amounts"] * 17},
        {"instruction_text": ""},
        {"instruction_text": "w" * 1001},
    ],
)
def test_incoherent_baseline(change: Fields) -> None:
    with pytest.raises(ValueError):
        parse("baseline_text", raw([{**MEASURE, **change}]))


@pytest.mark.parametrize(
    "change",
    [
        {"segment_id": ""},
        {"char_start": -1},
        {"char_start": True},
        {"char_end": 6001},
        {"char_end": 2},
        {"category": "AI_STATE"},
        {"amounts": []},
    ],
)
def test_incoherent_span(change: Fields) -> None:
    with pytest.raises(ValueError):
        parse("cue_proposal", raw([{**SUGGESTION, **change}]))


def test_proposals_grounded_but_never_overwrite_or_infer_amounts() -> None:
    source = speech()
    start = source.segments[0].text.index("bubbles")
    overlap = dict(SUGGESTION, char_start=start, char_end=start + 7)
    unsupported = dict(SUGGESTION, char_start=7, char_end=11, category="EXPLICIT_QUANTITY")
    suggestions = parse("cue_proposal", raw([SUGGESTION, overlap, unsupported]))
    assert isinstance(suggestions, Proposals)
    saved = suggestions.merge(source, "j" + "7" * 32, uuid4())
    assert saved.rules.cues and saved.rules.cues[0].original_quote == "bubbles"
    assert len(saved.extra) == 1 and saved.extra[0].quote(source) == "turn"
    assert saved.omitted == 2 and not saved.rules.cues[0].explicit_amounts
    full = suggestions.merge(speech(13), "j" + "7" * 32, uuid4())
    assert len(full.rules.cues) == 12 and full.rules.truncated_cues == 1
    assert full.omitted == 3 and not full.extra


@pytest.mark.parametrize(
    "change", [{"segment_id": "absent"}, {"char_end": 58}, {"char_start": 1, "char_end": 2}]
)
def test_quote_must_be_nonempty_and_within_one_segment(change: Fields) -> None:
    suggestions = parse("cue_proposal", raw([{**SUGGESTION, **change}]))
    assert isinstance(suggestions, Proposals)
    with pytest.raises(ValueError):
        suggestions.merge(speech(), "j" + "7" * 32, uuid4())
