"""Paired development comparisons from synthetic local selection receipts only."""

import asyncio
import csv
import io
import json
import subprocess
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from andaaz.comparison import Comparison, Design, assess, cases_csv, match
from andaaz.v1 import Label, Labels, ReferenceAmount, parse
from andaaz.v1_arrays import Baseline, Line
from andaaz.v1_evaluation import Summary
from test_inspection import GIT, NO, ROUTE, YES, Provider, book, same, sample


def reference(
    n: int, *, visible: bool = True, start: int = 3800, end: int = 5200, quantity: bool = False
) -> Label:
    return Label(
        label_id=f"test-{n}",
        category="EXPLICIT_QUANTITY" if quantity else "STATE",
        quote_text="two spoons ghee" if quantity else "bubbles",
        quote_start_ms=start,
        quote_end_ms=end,
        target_intervals=((3700, 3900),) if visible and not quantity else (),
        alignable=visible and not quantity,
        visibility="CLEAR" if visible and not quantity else "NONE",
        explicit_amounts=(ReferenceAmount(ingredient="ghee", unit="spoon", value="2"),)
        if quantity
        else (),
        expected_unknown=() if quantity else ("NOT_STATED",),
        needs_visual=not quantity,
        notes="",
        annotator="synthetic test only",
    )


def make_case(
    tmp_path: Path, *, answer: object = YES, visible: bool = True, dark: bool = False
) -> Comparison:
    scope = sample(dark=dark)
    history = book(tmp_path, scope)
    provider = Provider(answer, answer)
    run = asyncio.run(history.execute(history.inspect(), GIT, provider, same))
    assert run.documents is not None
    result = run.documents.result
    inputs = scope.prepare(result.run_id).evidence
    labels = Labels(
        schema_version="1.0",
        clip_id="test-only",
        role="DEVELOPMENT",
        clip_sha256=scope.speech.proxy_sha256,
        duration_ms=30000,
        guideline_version="synthetic",
        labels=(
            reference(1, visible=visible),
            reference(2, start=7600, end=9000, quantity=True),
            reference(3, start=14000, end=15000, visible=False),
        ),
    )
    design = Design(
        source_sha256=scope.permit.sha256,
        transcript=scope.speech,
        candidates=inputs,
        labels=labels,
        config_hash=ROUTE.config,
        prompt_hash=ROUTE.prompt_hash,
        git_sha=GIT,
        model_id=ROUTE.model,
        model_revision=ROUTE.revision,
        text_model_id="synthetic text",
    )
    text = Baseline(
        root=(
            Line(cue_id="c01", instruction_text="withheld", amounts=(), unknown=True),
            Line(
                cue_id="c02",
                instruction_text="synthetic",
                amounts=(ReferenceAmount(ingredient="ghee", value="7", unit="cup"),),
                unknown=False,
            ),
        )
    )
    return Comparison(design=design, result=result, baseline_text=text, text_failures=())


def scores(
    summary: Summary, system: str = "andaaz"
) -> dict[str, tuple[int | None, int | None, float | None]]:
    result = next(r for r in summary.systems if r.system == system)
    return {m.name: (m.numerator, m.denominator, m.value) for m in result.metrics}


def test_paired_timing_counts_and_serialization(tmp_path: Path) -> None:
    item = make_case(tmp_path)
    key = item.design.digest()
    summary, cases = assess(item, key)
    assert parse("eval_summary", summary.model_dump_json().encode()) == summary
    assert assess(Comparison.model_validate_json(item.model_dump_json()), key) == (summary, cases)
    a = scores(summary)
    assert a["cue_recall"] == (2, 3, 2 / 3)
    assert a["cue_precision"] == (2, 2, 1)
    assert a["cue_f1"] == (4, 5, 0.8)
    assert a["unknown_recall"] == (1, 2, 0.5)
    assert a["hidden_abstention"] == (0, 1, 0)
    assert a["amount_recall"] == (1, 1, 1)
    assert a["on_time"] == (1, 1, 1)
    assert a["selected_precision"] == (1, 1, 1)
    assert a["candidate_coverage"] == (1, 1, 1)
    assert a["missed"] == (None, None, 1)
    b = scores(summary, "baseline_nearest")
    assert b["on_time"] == (0, 1, 0) and b["within_2s"] == (1, 1, 1)
    t = scores(summary, "baseline_text")
    assert t["amount_precision"] == (0, 1, 0)
    assert t["on_time"] == (None, None, None)
    rendered = cases_csv(cases)
    assert rendered == cases_csv(assess(item, key)[1])
    assert all(s not in rendered for s in ("ghee", "bubbles", "test-1", "synthetic", "private/"))
    rows = list(csv.DictReader(io.StringIO(rendered)))
    assert len(rows) == 9 and sum(row["outcome"] == "missed" for row in rows) == 3
    nearest = next(
        row for row in rows if row["system"] == "baseline_nearest" and row["cue_index"] == "1"
    )
    assert nearest["selected_ms"] == "4500" and nearest["distance_ms"] == "601"
    with pytest.raises(ValueError):
        assess(item, "0" * 64)


@pytest.mark.parametrize(
    ("response", "dark", "expected"),
    [(NO, False, 1), ({}, False, 0), (NO, True, 0), (YES, False, 0)],
)
def test_only_a_real_refusal_gets_credit(
    tmp_path: Path, response: object, dark: bool, expected: int
) -> None:
    item = make_case(tmp_path, answer=response, visible=False, dark=dark)
    summary, _ = assess(item, item.design.digest())
    result = scores(summary)
    assert result["hidden_abstention"] == (expected, 2, expected / 2)
    assert result["hidden_selected"][-1] == int(response == YES)
    assert result["on_time"] == (0, 0, None)
    if response == {}:
        assert result["failures"][-1] == 1
        assert result["unknown_recall"] == (0, 2, 0)


def test_failures_are_explicit_and_missed_references_are_counted(tmp_path: Path) -> None:
    item = make_case(tmp_path)
    broken = Comparison(
        design=item.design,
        result=None,
        baseline_text=Baseline(root=()),
        text_failures=("c01", "c02"),
    )
    summary, _ = assess(broken, broken.design.digest())
    for name in ["andaaz", "baseline_text"]:
        assert scores(summary, name)["failures"][-1] == 2
        assert scores(summary, name)["amount_recall"] == (0, 1, 0)
        assert scores(summary, name)["unknown_recall"] == (0, 2, 0)
    assert scores(summary, "baseline_nearest")["amount_recall"] == (1, 1, 1)
    for bad in ((), ("c02",), ("c01", "c01"), ("c01", "c08")):
        with pytest.raises(ValueError):
            assess(broken.model_copy(update={"text_failures": bad}), broken.design.digest())


def test_time_matching_keeps_extras_and_ties_deterministic(tmp_path: Path) -> None:
    item = make_case(tmp_path)
    cues = item.design.candidates.cues
    rows = (reference(1, end=4600), reference(2), reference(3))
    assert match(rows, cues) == {1: 0}
    assert match((reference(1, start=1800, end=2000),), cues) == {0: 0}
    assert match((reference(1, start=1799, end=2000),), cues) == {}
    assert match((reference(1, start=80, end=3820),), cues) == {0: 0}
    labels = item.design.labels.model_copy(update={"labels": ()})
    design = item.design.model_copy(update={"labels": labels})
    summary, cases = assess(item.model_copy(update={"design": design}), design.digest())
    assert scores(summary)["selected_precision"] == (0, 1, 0)
    assert scores(summary)["cue_precision"] == (0, 2, 0)
    assert scores(summary)["missed"][-1] == 0 and len(cases) == 6
    assert scores(summary)["extra"][-1] == 2
    assert scores(summary)["amount_precision"] == (0, 1, 0)


@pytest.mark.parametrize(
    "key",
    [
        "role",
        "source",
        "proxy",
        "clock",
        "model",
        "prompt",
        "config",
        "git",
        "text",
        "time",
        "provider",
        "candidate",
        "quantity",
        "quote",
        "selection",
        "trial",
        "arm",
        "omitted",
    ],
)
def test_input_mutations_are_rejected_even_with_a_new_digest(tmp_path: Path, key: str) -> None:
    data: dict[str, Any] = make_case(tmp_path).model_dump(mode="json")
    plan = data["design"]
    result = data["result"]
    cards = result["recipe"]["cue_cards"]
    changes: dict[str, tuple[dict[str, Any], str, object]] = {
        "role": (plan["labels"], "role", "HELD_OUT"),
        "source": (plan, "source_sha256", "f" * 64),
        "proxy": (plan["labels"], "clip_sha256", "e" * 64),
        "clock": (plan["labels"], "duration_ms", 30001),
        "model": (plan, "model_id", "another"),
        "prompt": (plan, "prompt_hash", "e" * 64),
        "config": (plan, "config_hash", "f" * 64),
        "git": (plan, "git_sha", "1" * 40),
        "text": (plan["transcript"]["segments"][0], "text", "foreign words"),
        "time": (cards[0], "start_ms", 3799),
        "provider": (cards[0]["provider"], "tokens_in", 101),
        "candidate": (plan["candidates"]["cues"][0]["candidate_frames"][0], "timestamp_ms", 3690),
        "quantity": (cards[1]["explicit_amounts"][0], "value", "3"),
        "quote": (cards[1], "original_quote", "other"),
        "selection": (cards[0], "selected_timestamp_ms", 3800),
        "trial": (plan["candidates"], "job_id", "j" + "f" * 32),
        "arm": (data, "text_failures", ["c01"]),
        "omitted": (result["stats"], "truncated_cues", 1),
    }
    target, name, value = changes[key]
    target[name] = value
    with pytest.raises(ValueError):
        item = Comparison.model_validate_json(json.dumps(data))
        assess(item, item.design.digest())


def test_offline_cli_emits_no_quotes_identities_or_paths(tmp_path: Path) -> None:
    item = make_case(tmp_path)

    def run(args: list[str], raw: bytes, code: int = 0) -> bytes:
        out = subprocess.run(
            [".venv/bin/python", "-m", "scripts.compare_v1", *args],
            input=raw,
            capture_output=True,
            timeout=12,
        )
        assert out.returncode == code
        assert all(
            s not in (out.stdout + out.stderr)
            for s in (b"ghee", b"test-only", b"private/", b"Traceback", b"bubbles")
        )
        return out.stdout

    key = item.design.digest()
    assert run(["freeze"], item.design.model_dump_json().encode()).strip() == key.encode()
    raw = item.model_dump_json().encode()
    stamp = sha256(raw).hexdigest()
    assert run(["seal", key], raw).strip() == stamp.encode()
    assert (
        run(["summary", key, stamp], raw).strip() == assess(item, key)[0].model_dump_json().encode()
    )
    assert run(["cases", key, stamp], raw).decode() == cases_csv(assess(item, key)[1])
    assert not run(["cases", key], raw, 2)
    assert not run(["cases", key, stamp], raw + b" ", 2)
    assert not run(["cases", key, stamp], raw.replace(b'"7"', b'"8"'), 2)
    for invalid in (
        b'{"secret": "bubbles"}',
        raw.replace(b'"design":', b'"design":null,"design":', 1),
        raw + b"oops",
    ):
        assert not run(["seal", key], invalid, 2)
    assert not run(["summary", "0" * 64, stamp], raw, 2)


def test_make_targets_bind_the_same_bytes_through_all_stages(tmp_path: Path) -> None:
    item = make_case(tmp_path)
    raw = item.model_dump_json().encode()
    key = item.design.digest()
    stamp = sha256(raw).hexdigest()
    for name, expected in (
        ("freeze", key),
        ("seal", stamp),
        ("summary", assess(item, key)[0].model_dump_json()),
        ("cases", cases_csv(assess(item, key)[1]).rstrip()),
    ):
        data = item.design.model_dump_json().encode() if name == "freeze" else raw
        out = subprocess.run(
            ["make", "-s", "compare-" + name, "FREEZE=" + key, "COMPARISON_SHA256=" + stamp],
            input=data,
            capture_output=True,
            check=True,
            timeout=12,
        )
        assert out.stdout.decode().rstrip() == expected
