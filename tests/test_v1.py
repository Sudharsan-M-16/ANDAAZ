"""Synthetic interchange only. No labels, media, translator or predicted output from any study."""

import json
import subprocess
import sys
from typing import Any

import pytest

from andaaz.v1 import Labels, Translation, parse


def document() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "clip_id": "unit",
        "clip_sha256": "a" * 64,
        "duration_ms": 30_000,
        "role": "DEVELOPMENT",
        "guideline_version": "1",
        "labels": [
            {
                "label_id": "l1",
                "category": "DEICTIC_QUANTITY",
                "quote_text": "this much",
                "quote_start_ms": 0,
                "quote_end_ms": 500,
                "target_intervals": [[250, 500], [650, 800]],
                "alignable": True,
                "visibility": "CLEAR",
                "explicit_amounts": [],
                "expected_unknown": ["AMBIGUOUS_GESTURE"],
                "needs_visual": True,
                "notes": "",
                "annotator": "synthetic",
            }
        ],
    }


def encode(data: object) -> bytes:
    return json.dumps(data, ensure_ascii=False).encode()


def test_label_roundtrip_and_boundary() -> None:
    body = document()
    for role in ["DEVELOPMENT", "HELD_OUT"]:
        body["role"] = role
        obj = parse("labels", encode(body))
        assert isinstance(obj, Labels)
        assert obj.model_dump(mode="json") == body
        obj.verify(clip="a" * 64, duration_ms=30000, role=role)
        for clip, duration, hint in (
            ("b" * 64, 30000, role),
            ("a" * 64, 30001, role),
            ("a" * 64, 30000, "unknown"),
        ):
            with pytest.raises(ValueError):
                obj.verify(clip=clip, duration_ms=duration, role=hint)
    row = body["labels"][0]
    row.update(
        alignable=False,
        visibility="NONE",
        target_intervals=[],
        needs_visual=False,
        category="EXPLICIT_QUANTITY",
        quote_text="two spoons ghee",
        explicit_amounts=[{"ingredient": "ghee", "unit": "spoon", "value": "2"}],
        expected_unknown=[],
    )
    assert parse("labels", encode(body)).model_dump(mode="json") == body


@pytest.mark.parametrize(
    "patch",
    [
        {"label_id": ""},
        {"quote_start_ms": False},
        {"quote_start_ms": 500},
        {"quote_end_ms": 30_001},
        {"alignable": False},
        {"needs_visual": False},
        {"visibility": "NONE"},
        {"target_intervals": [[1, 10], [0, 2]]},
        {"target_intervals": [[1, 1]]},
        {"target_intervals": [[0, 30_001]]},
        {"target_intervals": []},
        {"target_intervals": [[1, 2, 3]]},
        {"annotator": " "},
        {"expected_unknown": ["other"]},
        {"extra": "leak"},
        {"notes": "a" * 1001},
        {"explicit_amounts": [{"ingredient": "rice", "value": "-1", "unit": "cup"}]},
        {"explicit_amounts": [{"ingredient": "rice", "value": "1", "unit": "cup", "other": "xx"}]},
    ],
)
def test_bad_annotations(patch: dict[str, object]) -> None:
    body = document()
    body["labels"][0].update(patch)
    with pytest.raises(ValueError):
        parse("labels", encode(body))


def test_envelope_refuses_ambiguous_or_displaced_labels() -> None:
    data = document()
    for patch in [
        {"clip_sha256": "not a digest"},
        {"duration_ms": 180_001},
        {"schema_version": "2.0"},
        {"role": "test"},
        {"labels": data["labels"] * 2},
        {"unexpected": "leak"},
        {"labels": data["labels"] * 101},
    ]:
        with pytest.raises(ValueError):
            parse("labels", encode(data | patch))
    first = data["labels"][0]
    data["labels"].insert(0, first | {"label_id": "other", "quote_start_ms": 450})
    with pytest.raises(ValueError):
        parse("labels", encode(data))


def test_marked_translation_is_data_only() -> None:
    data = {"text": "Quoted example", "provenance": "MACHINE"}
    translated = parse("translation_result", encode(data))
    assert isinstance(translated, Translation) and translated.model_dump() == data
    for patch in [
        {"provenance": "HUMAN"},
        {"text": ""},
        {"text": "   "},
        {"text": 2},
        {"text": "t" * 1001},
        {"source": "span"},
    ]:
        with pytest.raises(ValueError):
            parse("translation_result", encode(data | patch))


@pytest.mark.parametrize(
    "raw",
    [
        b'{"text":"first","text":"next","provenance":"MACHINE"}',
        b'{"text":"ok","provenance":"MACHINE"} []',
        b'{"text":NaN,"provenance":"MACHINE"}',
        b'{"text":1e900,"provenance":"MACHINE"}',
        b"null",
        b"\xff",
        b" " * 4_194_305,
        b"[" * 3000,
    ],
)
def test_strict_json(raw: bytes) -> None:
    with pytest.raises(ValueError):
        parse("translation_result", raw)


def test_tool_never_prints_annotator_or_input() -> None:
    private = b"private-sentinel"
    for kind, payload, code in [
        ("labels", encode(document()), 0),
        ("labels", encode(document() | {"bad": private.decode()}), 2),
        ("unknown", private, 2),
    ]:
        proc = subprocess.run(
            [sys.executable, "-m", "scripts.contract_check", kind],
            input=payload,
            capture_output=True,
            timeout=10,
            check=False,
        )
        assert proc.returncode == code and private not in proc.stdout + proc.stderr
        assert (
            b"synthetic" not in proc.stdout + proc.stderr
            and b"this much" not in proc.stdout + proc.stderr
        )
