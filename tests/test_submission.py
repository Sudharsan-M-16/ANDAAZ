"""Competition claims must stay tied to actual reviewed scenes and dependencies."""

import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("submission", Path("scripts/submission.py"))
assert spec and spec.loader
submission = importlib.util.module_from_spec(spec)
spec.loader.exec_module(submission)


def test_all_five_criteria_need_real_evidence_and_exact_times() -> None:
    submission.check()
    tasks = submission.verified_tasks(json.loads(Path("docs/tasks.json").read_bytes()))
    plan = json.loads(Path("scripts/film/edit.json").read_bytes())
    rows = json.loads(Path("docs/submission/judging.json").read_bytes())
    with pytest.raises(ValueError, match="criteria"):
        submission.judging(rows[1:], tasks, plan)
    rows[1]["scenes"]["reverse"] = 125
    with pytest.raises(ValueError, match="time"):
        submission.judging(rows, tasks, plan)
    del rows[1]["scenes"]["reverse"]
    with pytest.raises(ValueError, match="Strands"):
        submission.judging(rows, tasks, plan)


def test_an_ordinary_document_cannot_replace_the_filmed_receipt() -> None:
    rows = json.loads(Path("docs/submission/judging.json").read_bytes())
    rows[1]["evidence"] = ["README.md"]
    with pytest.raises(ValueError, match="Strands"):
        submission.judging(
            rows,
            submission.verified_tasks(json.loads(Path("docs/tasks.json").read_bytes())),
            json.loads(Path("scripts/film/edit.json").read_bytes()),
        )


def test_broken_or_blocked_dependencies_cannot_be_reported_verified() -> None:
    data = json.loads(Path("docs/tasks.json").read_bytes())
    manifest = {t["id"]: t for t in data["tasks"]}
    manifest["p2-trace"]["depends_on"] = ["p4-film"]
    with pytest.raises(ValueError, match="cycle"):
        submission.verified_tasks(data)
    manifest["p2-trace"]["depends_on"] = ["missing"]
    with pytest.raises(ValueError, match="dependency"):
        submission.verified_tasks(data)
    manifest["p2-trace"]["depends_on"] = ["phase2-evaluation"]
    with pytest.raises(ValueError, match="blocked"):
        submission.verified_tasks(data)
