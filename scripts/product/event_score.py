"""Offline recount of exact-and-relevant candidate coverage. No private inputs or inference."""

from collections import Counter

from scripts.rc2.media import DEV

from .events import OUT, Row, write
from .navigation import check
from .ordering import read
from .sheets import EVENTS, INVENTORY, exact_times, retained
from .vision import PUBLIC

REVIEW = PUBLIC / "event-review.json"
GRADING = "fc70a984216d49d6f6051f0c06af4f141666c2779415b97cfb76a04da7b9d475"
SCORES = PUBLIC / "event-scores.json"


def evidence(
    name: str, nav: Row, records: list[Row], ranges: list[list[object]]
) -> dict[tuple[int, int], bool]:
    keys = exact_times(nav)
    if [(f["ref"], f["at"]) for f in records] != keys:
        raise ValueError("frame inventory mismatch")
    previous = retained(name)
    result: dict[tuple[int, int], bool] = {}
    for left, right, passed, note in ranges:
        if (
            type(left) is not int
            or type(right) is not int
            or left != len(result)
            or right < left
            or right >= len(keys)
            or type(passed) is not bool
            or not isinstance(note, str)
            or not note.strip()
        ):
            raise ValueError("invalid review run")
        for index in range(left, right + 1):
            key = keys[index]
            if (
                previous.get(key) is not records[index]["retained"]
                or previous.get(key, passed) is not passed
            ):
                raise ValueError("prior grade conflict")
            result[key] = passed
    if len(result) != len(keys):
        raise ValueError("incomplete review")
    return result


def recount() -> Row:
    check(OUT, EVENTS)
    check(REVIEW, GRADING)
    review = read(REVIEW)
    check(INVENTORY, review["inventory"])
    library = read(INVENTORY)
    if library["schedule"] != EVENTS or review["origin"] != "provisional-ai":
        raise ValueError("wrong scope")
    data = read(OUT)["recordings"]
    totals: dict[str, Counter[str]] = {}
    details: Row = {}
    for name in DEV:
        nav = data[name]["navigation"]
        grades = evidence(name, nav, library["recordings"][name], review["recordings"][name])
        results: Row = {}
        for key, arm in nav.items():
            cases = arm["cases"]
            hits = [c["ref"] for c in cases if any(grades[c["ref"], t] for t in c["exact"])]
            missed = [c["ref"] for c in cases if c["visible"] and c["ref"] not in hits]
            result = dict(
                exact_and_relevant=len(hits),
                visible=len(hits) + len(missed),
                exact=arm["counts"]["exact"],
                visible_without_tick=sum(not c["exact"] and c["visible"] for c in cases),
                hidden=arm["counts"]["hidden"],
                without_support=arm["counts"]["exact"] - len(hits),
            )
            totals.setdefault(key, Counter()).update(result)
            results[key] = dict(counts=result, hits=hits, missed=missed)
            print(name, key, "joint/exact/visible", len(hits), result["exact"], result["visible"])
        for r in results.values():
            r["lost_vs_local3"] = sorted(set(results["local3"]["hits"]) - set(r["hits"]))
            r["gained_vs_local3"] = sorted(set(r["hits"]) - set(results["local3"]["hits"]))
        details[name] = results
    return dict(
        grade_sha256=GRADING,
        schedule_sha256=EVENTS,
        origin=review["origin"],
        totals={k: dict(v) for k, v in totals.items()},
        recordings=details,
    )


if __name__ == "__main__":
    summary = recount()
    print("Provisional AI-assisted grades. Development only.", summary["totals"])
    write(SCORES, summary)
