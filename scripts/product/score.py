"""Recount public, redacted cases against the fixed provisional grade sheet. No model."""

import json
from collections import Counter
from statistics import median
from typing import Any

from pydantic import TypeAdapter
from scripts.rc2.media import DEV, DOCS, once
from scripts.rc2.trace import verify_turn

from andaaz.alignment import unique_fields
from andaaz.contracts import Observation
from andaaz.inputs import digest
from andaaz.proof import sha
from andaaz.scene import WORDING, Choice
from andaaz.scoring import SLACK
from andaaz.strands_local import Turn

from .adapter import REVIEWED
from .vision import GRADES, PLANS, PUBLIC, config

Row = dict[str, Any]


def traditional(phrase: str, marks: list[str]) -> bool:
    label = TypeAdapter(Observation).validate_python(phrase)
    # All other v1 statements include a material/vessel or action absent from the grades.
    return (label == "A spoon is in the mixture." and "spoon" in marks) or (
        label == "Powder sits on the surface." and "powder" in marks
    )


def review(row: Row, item: Row, grade: Row, *, classic: bool, second: bool) -> Row:
    label, feature = item["answer"], item["feature"]
    target = row["target_ms"]
    if row["candidates_ms"] != [x["at"] for x in grade["frames"]]:
        raise ValueError("displaced frames")
    at = None
    relevant = caption_ok = None
    display = (
        label not in ("unavailable", "none")
        and feature not in ("uncertain", None)
        and (not second or item["visible"] == "yes")
    )
    if label not in ("unavailable", "none"):
        frame = grade["frames"][("A", "B", "C").index(label)]
        at = frame["at"]
        relevant = frame["relevant"]
        if display:
            if not isinstance(feature, str):
                raise ValueError("invalid caption")
            caption_ok = (
                traditional(feature, frame["marks"]) if classic else feature in frame["marks"]
            )
    delta = (
        min((max(a - at, at - b + 1, 0) for a, b in target), default=None)
        if at is not None
        else None
    )
    return dict(
        recording=grade["clip"],
        index=grade["index"],
        reference=row["reference"],
        targets=target,
        choice=label,
        at=at,
        distance_ms=delta,
        relevant=relevant,
        shown=feature if display else None,
        phrase_supported=caption_ok,
        visible_option=any(x["relevant"] for x in grade["frames"]),
    )


def counts(rows: list[Row]) -> dict[str, int]:
    c: Counter[str] = Counter()
    for x in rows:
        pick = x["at"] is not None
        delta = x["distance_ms"]
        abstain = x["choice"] == "none"
        c.update(
            attempted=1,
            matched_visible=int(bool(x["targets"])),
            selected=int(pick),
            exact=int(delta == 0),
            within_2s=int(delta is not None and delta <= SLACK),
            relevant=int(x["relevant"] is True),
            displayed=int(x["shown"] is not None),
            supported=int(x["phrase_supported"] is True),
            unsupported=int(x["phrase_supported"] is False),
            withheld_on_pick=int(pick and x["shown"] is None),
            useful=int(x["phrase_supported"] is True and x["relevant"] is True),
            useful_exact=int(
                x["phrase_supported"] is True and x["relevant"] is True and delta == 0
            ),
            abstained=int(abstain),
            abstained_hidden=int(abstain and not x["targets"]),
            abstained_no_relevant_candidate=int(abstain and not x["visible_option"]),
            no_relevant_candidate=int(not x["visible_option"]),
            selection_failure=int(x["choice"] == "unavailable"),
        )
    return dict(c)


def pool(rows: list[Row]) -> Row:
    return dict(
        totals=counts(rows),
        per_recording={clip: counts([r for r in rows if r["recording"] == clip]) for clip in DEV},
        omit_one_recording={
            clip: counts([r for r in rows if r["recording"] != clip]) for clip in DEV
        },
        cases=rows,
    )


def scored() -> Row:
    if digest(PUBLIC / "grades.json") != GRADES:
        raise ValueError("replaced pregrades")
    grades = json.loads((PUBLIC / "grades.json").read_bytes())
    if digest(DOCS / "sdk-trace.json") != grades["trace"]:
        raise ValueError("changed baseline")
    old = json.loads((DOCS / "sdk-trace.json").read_bytes())["records"]
    old_reviews = json.loads((DOCS / "camera-results.json").read_bytes())["cases"]
    data = json.loads((DOCS / "trial-results.json").read_bytes())
    lookup = {
        (name, r["prediction"]): r
        for name in DEV
        for r in data[name]["cases"]
        if r["prediction"] is not None
    }
    base: list[Row] = []
    nearest: list[Row] = []
    first: list[Row] = []
    result: Row = {
        "grades": GRADES,
        "status": "AI-assisted development only",
        "references": sum(len(x["cases"]) for x in data.values()),
        "all_visible": sum(x["visible"] for x in data.values()),
        "missed": [
            {"recording": key, "reference": r["reference"], "visible": bool(r["target_ms"])}
            for key in DEV
            for r in data[key]["cases"]
            if r["prediction"] is None
        ],
        "text_only": {"attempted": len(old), "visual_decisions": 0, "visual_metrics": None},
    }
    for g, o, v in zip(grades["rows"], old, old_reviews, strict=True):
        row = lookup[g["clip"], g["index"]]
        if (o["recording"], o["trial_index"], o["vision"]["quote_sha256"], o["candidates_ms"]) != (
            g["clip"],
            g["index"],
            g["quote_sha256"],
            row["candidates_ms"],
        ):
            raise ValueError("original case changed")
        choice = review(
            row,
            dict(answer=o["selected_id"] or "none", feature=None),
            g,
            classic=True,
            second=False,
        )
        if (choice["at"], choice["relevant"]) != (v["at_ms"], v["relevant"]):
            raise ValueError("relevance disagreement")
        choice["phrase_supported"] = v["original_supported"]
        choice["shown"] = "original-v1" if choice["at"] is not None else None
        base.append(choice)
        for arm, selected in ((nearest, row["nearest_ms"]), (first, row["candidates_ms"][0])):
            label = "ABC"[row["candidates_ms"].index(selected)]
            arm.append(review(row, dict(answer=label, feature=None), g, classic=True, second=False))
    result["nearest"] = pool(nearest)
    result["first"] = pool(first)
    result["classic-4b"] = pool(base)
    for plan, (name, stage) in PLANS.items():
        source = json.loads(
            (PUBLIC / (plan + ".json")).read_bytes(), object_pairs_hook=unique_fields
        )
        if source["grades"] != GRADES or source["arm"] != plan:
            raise ValueError("wrong experimental arm")
        original: list[Row] = []
        checked: list[Row] = []
        turns: list[Turn] = []
        failures = 0
        for g, item in zip(grades["rows"], source["records"], strict=True):
            if (item["clip"], item["index"]) != (g["clip"], g["index"]):
                raise ValueError("case order changed")
            row = lookup[g["clip"], g["index"]]
            hashes = tuple(x["sha256"] for x in g["frames"])
            primary = item["selection"]
            check = item["review"]
            if (check is not None) != (
                stage == "property" and item["feature"] not in (None, "uncertain")
            ):
                raise ValueError("unexpected extra turn")
            for record in (primary, check):
                if record is None:
                    continue
                kind = stage if record is primary else "verify"
                if (
                    record["model"] != name
                    or record["weights"] != REVIEWED[name]
                    or record["stage"] != kind
                    or record["config"] != config(kind)
                ):
                    raise ValueError("different model or settings")
                turn = Turn.model_validate_json(json.dumps(record["turn"]))
                if record["status"] == "ok":
                    if record is primary:
                        verify_turn(turn, g["quote_sha256"], hashes)
                    else:
                        prop = Choice.model_validate(
                            dict(frame=item["answer"], feature=item["feature"])
                        )
                        verify_turn(
                            turn, sha(WORDING[prop.feature]), (hashes["ABC".index(prop.frame)],)
                        )
                else:
                    failures += 1
                turns.append(turn)
            original.append(review(row, item, g, classic=stage == "classic", second=False))
            if stage == "property":
                checked.append(review(row, item, g, classic=False, second=True))
        result[plan] = pool(original)
        if checked:
            result[plan + "-verified"] = pool(checked)
        result[plan]["execution"] = dict(
            sha256=digest(PUBLIC / (plan + ".json")),
            attempts=len(turns),
            errors=failures,
            input_tokens=sum(t.input_tokens or 0 for t in turns),
            output_tokens=sum(t.output_tokens or 0 for t in turns),
            sdk_ms=sum(t.elapsed_ms for t in turns),
            median_turn_ms=median(t.elapsed_ms for t in turns),
        )
    return result


if __name__ == "__main__":
    summary = scored()
    for key, x in summary.items():
        if isinstance(x, dict) and "totals" in x:
            print(key, json.dumps(x["totals"], sort_keys=True))
    once(PUBLIC / "vision-results.json", json.dumps(summary, indent=2, allow_nan=False) + "\n")
