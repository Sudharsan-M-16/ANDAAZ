"""Partition the 41 known development outcomes. No media, model or held-out input."""

from collections import Counter
from typing import Any

from scripts.rc2.media import DEV, DOCS

from andaaz.evidence import MAX_CUES
from andaaz.inputs import digest

from .ordering import STUDY, read, save
from .vision import GRADES, PUBLIC

TRIAL = "da465a765f580b6711dec68370e06c8a4990bfff79aa8e0338c1840b2fca10a8"
REPORT = PUBLIC / "losses.json"
CONTROLS = ("first", "nearest")
ARMS = (
    *CONTROLS,
    "classic-4b",
    "classic-8b",
    "property-4b",
    "property-8b",
    "property-4b-verified",
    "property-8b-verified",
)
Row = dict[str, Any]


def classify(source: Row, frames: list[Row], pick: Row, *, control: bool) -> str:
    """First missing condition. Only a single jointly relevant and exact frame can pass."""
    targets: list[list[int]] = source["target_ms"]
    times = [f["at"] for f in frames]
    if (
        times != source["candidates_ms"]
        or pick["targets"] != targets
        or pick["reference"] != source["reference"]
        or pick["index"] != source["prediction"]
    ):
        raise ValueError("different candidate universe")
    if pick["at"] is not None:
        frame = frames[times.index(pick["at"])]
        if pick["relevant"] is not frame["relevant"]:
            raise ValueError("inconsistent relevance")
    if not targets:
        return "hidden_abstained" if pick["choice"] == "none" else "hidden_other"
    exact = {t for t in times if any(start <= t < end for start, end in targets)}
    joint = {f["at"] for f in frames if f["at"] in exact and f["relevant"]}
    if not exact:
        return "no_exact_photo"
    if not joint:
        return "no_joint_photo"
    if pick["at"] not in joint:
        return "selection_withheld" if pick["choice"] == "none" else "selection_miss"
    if control:
        return "usable_photo"
    if pick["shown"] is None:
        return "caption_withheld"
    return "useful_exact" if pick["phrase_supported"] is True else "unsupported_caption"


def partition(sources: Row, grades: list[Row], study: Row) -> list[Row]:
    result: list[Row] = []
    rows = iter(zip(grades, *(study[arm]["cases"] for arm in ARMS), strict=True))
    missed = iter(study["missed"])
    for clip in DEV:
        for ref, source in enumerate(sources[clip]["cases"]):
            visible = bool(source["target_ms"])
            if source["reference"] != ref:
                raise ValueError("reference order changed")
            case = dict(recording=clip, reference=ref, visible=visible)
            statuses: dict[str, str]
            if source["prediction"] is None:
                if next(missed, None) != case:
                    raise ValueError("missing reference")
                name = "visible_missed" if visible else "hidden_missed"
                statuses = dict.fromkeys(ARMS, name)
            else:
                group = next(rows, ())
                if not group or (group[0]["clip"], group[0]["index"]) != (
                    clip,
                    source["prediction"],
                ):
                    raise ValueError("displaced request")
                statuses = {}
                for arm, pick in zip(ARMS, group[1:], strict=True):
                    if pick["recording"] != clip:
                        raise ValueError("displaced decision")
                    statuses[arm] = classify(
                        source, group[0]["frames"], pick, control=arm in CONTROLS
                    )
            result.append({**case, "outcome": statuses})
    if next(rows, None) is not None or next(missed, None) is not None:
        raise ValueError("extra rows")
    return result


def counts(rows: list[Row]) -> Row:
    visible = sum(r["visible"] for r in rows)
    by_arm = {a: dict(Counter(r["outcome"][a] for r in rows)) for a in ARMS}
    common = by_arm["first"]
    detected = visible - common.get("visible_missed", 0)
    exact = detected - common.get("no_exact_photo", 0)
    joint = exact - common.get("no_joint_photo", 0)
    return dict(
        instructions=len(rows),
        cap=sum(min(MAX_CUES, n) for n in Counter(r["recording"] for r in rows).values()),
        visible=visible,
        detected_visible=detected,
        any_exact=exact,
        jointly_possible=joint,
        outcomes=by_arm,
    )


def recount() -> Row:
    paths = {
        PUBLIC / "grades.json": GRADES,
        PUBLIC / "vision-results.json": STUDY,
        DOCS / "trial-results.json": TRIAL,
    }
    if any(p.is_symlink() or digest(p) != sha for p, sha in paths.items()):
        raise ValueError("frozen development inputs changed")
    study = read(PUBLIC / "vision-results.json")
    data = read(DOCS / "trial-results.json")
    cases = partition(data, read(PUBLIC / "grades.json")["rows"], study)
    totals = counts(cases)
    for arm in ARMS:
        outcomes = totals["outcomes"][arm]
        if (
            sum(outcomes.values()) != study["references"]
            or totals["visible"] != study["all_visible"]
            or outcomes.get("useful_exact", 0) != study[arm]["totals"]["useful_exact"]
        ):
            raise ValueError("inconsistent loss attribution")
    return dict(
        scope="Post hoc, provisional AI-assisted development only",
        inputs={p.name: sha for p, sha in paths.items()},
        totals=totals,
        recordings={k: counts([r for r in cases if r["recording"] == k]) for k in DEV},
        cases=cases,
    )


if __name__ == "__main__":
    data = recount()
    save(REPORT, data)
    for key, group in {"total": data["totals"], **data["recordings"]}.items():
        print(key, {k: v for k, v in group.items() if k != "outcomes"})
    for name, outcomes in data["totals"]["outcomes"].items():
        print(name, outcomes)
    print(digest(REPORT))
