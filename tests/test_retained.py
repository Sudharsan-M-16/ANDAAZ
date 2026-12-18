"""Recheck the real recorded sample offline without seeing private labels or invoking AI."""

import csv
from pathlib import Path

import pytest

from andaaz.evidence import Result, truncated
from andaaz.inputs import digest, held_out_source
from andaaz.scoring import Scores, predictions
from andaaz.study import Freeze, Run, verify_run

FOLDER = Path("evals/results")
MANIFEST = Path("docs/evaluation/freeze.json")


def test_study_integrity_and_denominators() -> None:
    fixed = Freeze.model_validate_json(MANIFEST.read_bytes())
    result = Result.model_validate_json((FOLDER / "result.json").read_bytes())
    run = Run.model_validate_json((FOLDER / "run.json").read_bytes())
    scores = Scores.model_validate_json((FOLDER / "summary.json").read_bytes())
    snapshot = digest(FOLDER / "result.json")
    verify_run(run, result, fixed, digest(MANIFEST), snapshot)
    assert result.source == held_out_source()
    assert fixed.origin == "provisional-ai" and truncated(result.transcript) == 0
    assert all(digest(Path(p)) == checksum for p, checksum in fixed.files.items())
    assert all(len(t.vision) == 1 and not t.text.image_sha256 for t in run.calls)
    outputs = predictions(result, tuple(trial.control.measures for trial in run.calls))
    with (FOLDER / "per_case.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == fixed.references + scores.unmatched == 14
    assert sum(int(r["matched"]) for r in rows) == scores.cue_recall.count
    assert sum(r["outcome"] == "miss" for r in rows) == scores.missed
    pairs = sorted([r for r in rows if r["cue"]], key=lambda r: int(r["cue"]))
    for r, p in zip(pairs, outputs, strict=True):
        assert int(r["nearest_ms"]) == p.nearest and int(r["selected_ms"]) == p.selected
    for system, column in [
        (scores.nearest, "nearest_error_ms"),
        (scores.andaaz, "selected_error_ms"),
    ]:
        distances = [int(r[column]) for r in pairs if r[column]]
        assert system.timing_hits and system.within_2s
        assert system.timing_hits.count == distances.count(0)
        assert system.within_2s.count == sum(e <= 2000 for e in distances)
        assert system.timing_hits.total == len(distances)
    trial = run.calls[0]
    for modified in (
        run.model_copy(update={"snapshot_sha256": "a" * 64}),
        run.model_copy(update={"calls": run.calls[:-1]}),
        run.model_copy(update={"calls": run.calls[::-1]}),
        run.model_copy(
            update={"calls": (trial.model_copy(update={"text": trial.vision[0]}), *run.calls[1:])}
        ),
        run.model_copy(
            update={
                "calls": (
                    trial.model_copy(
                        update={"vision": (trial.vision[0].model_copy(update={"stop": "error"}),)}
                    ),
                    *run.calls[1:],
                )
            }
        ),
    ):
        with pytest.raises(ValueError):
            verify_run(modified, result, fixed, digest(MANIFEST), snapshot)
