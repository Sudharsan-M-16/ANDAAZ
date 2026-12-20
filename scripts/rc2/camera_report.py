"""Reconcile the pregraded projections and each local check offline."""

import json
from collections import Counter
from typing import NamedTuple

from pydantic import TypeAdapter

from andaaz.contracts import Visual
from andaaz.evidence import Result
from andaaz.inputs import digest
from andaaz.pipeline import SNAPSHOT
from andaaz.study import Control

from .assess import prediction, reviewed, saved
from .media import BASE, DEV, DOCS, once
from .observe import (
    PHRASES,
    Property,
    Receipt,
    address,
    allow,
    check_inputs,
    eligible,
    project,
    validated,
)
from .trial import trial_requests


class Grade(NamedTuple):
    at: int | None
    prop: Property | None
    supported: bool | None
    note: str


def audit() -> None:
    check_inputs()
    manual = json.loads((DOCS / "projection-review.json").read_bytes())
    if manual["origin"] != "provisional-ai" or manual["version"] != "contact-and-stream-v1":
        raise ValueError("missing provisional grades")
    details: list[dict[str, object]] = []
    count = Counter[str]()
    for name in DEV:
        requests = trial_requests(name)
        batch = saved(name, requests, baseline=False)
        outputs = tuple(prediction(p, r) for p, r in zip(batch.pairs, requests, strict=True))
        prior = reviewed(DOCS / "trial-review.json", name, outputs)
        grades = TypeAdapter(list[Grade]).validate_python(manual[name])
        for pair, old, grade in zip(batch.pairs, prior, grades, strict=True):
            answer = pair.vision.answer
            if isinstance(answer, Control):
                raise ValueError("a text control cannot validate a picture")
            prop = project(answer.observation) if isinstance(answer, Visual) else None
            if (
                grade.at != old.at
                or prop != grade.prop
                or (prop is None) != (grade.supported is None)
                or not grade.note.strip()
            ):
                raise ValueError("incorrect grade assignment")
            row: dict[str, object] = dict(
                recording=name,
                index=pair.index,
                at_ms=old.at,
                selection=answer.kind,
                original_supported=old.supported,
                relevant=old.relevant,
                projection=prop,
                projection_supported=grade.supported,
                check=None,
            )
            details.append(row)
            count["attempted"] += 1
            if old.at is None:
                count[answer.kind] += 1
                continue
            count["selected"] += 1
            count["original_correct"] += int(old.supported is True)
            count["projected"] += int(prop is not None)
            count["projection_correct"] += int(grade.supported is True)
            sample = eligible(pair)
            marks = None
            if sample is not None:
                key, path = address(BASE / name, pair, sample)
                if path.is_symlink() or path.stat().st_size > 8192:
                    raise ValueError("invalid receipt")
                receipt = Receipt.model_validate_json(path.read_bytes())
                marks = validated(receipt, key, sample)
                count["checks"] += 1
                count["failed_checks"] += int(marks is None)
                count["sdk_wall_ms"] += receipt.elapsed_ms
                count["input_tokens"] += receipt.tokens_in or 0
                count["output_tokens"] += receipt.tokens_out or 0
                row["check"] = {
                    **receipt.model_dump(exclude={"raw"}),
                    "marks": marks.model_dump() if marks else None,
                    "private_receipt_sha256": digest(path),
                }
            show = allow(prop, marks)
            row["rendered"] = PHRASES[prop] if prop and show else None
            count["rendered"] += int(show)
            count["correct"] += int(show and grade.supported is True)
            count["lost_supported"] += int(
                old.supported is True and (not show or grade.supported is not True)
            )
            count["relevant_and_supported"] += int(
                show and grade.supported is True and old.relevant is True
            )
    count["withheld"] = count["selected"] - count["rendered"]
    lesson = Result.model_validate_json(SNAPSHOT.read_bytes())
    legacy = [x.alignment for x in lesson.moments if isinstance(x.alignment, Visual)]
    regression = {
        "selected": len(legacy),
        "representable": sum(project(a.observation) is not None for a in legacy),
        "new_model_calls": 0,
    }
    data = dict(
        review="provisional-ai",
        frozen_inputs_sha256=digest(DOCS / "camera-inputs.json"),
        measures=dict(count),
        mugu_vocabulary_only=regression,
        cases=details,
    )
    once(DOCS / "camera-results.json", json.dumps(data, indent=2, allow_nan=False) + "\n")
    print(json.dumps(dict(count), sort_keys=True))
    print("Mugu vocabulary coverage", json.dumps(regression, sort_keys=True))


if __name__ == "__main__":
    audit()
