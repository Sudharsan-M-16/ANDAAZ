"""Offline comparison of motion, detail and short player brackets on the fixed study."""

from collections import Counter
from collections.abc import Sequence

from scripts.rc2.media import DEV

from andaaz.motion import ARMS

from .event_score import GRADING, INVENTORY, OUT, REVIEW, evidence
from .events import Row, write
from .motion_study import PROTOCOL, REVIEWED, SCHEDULE, fresh
from .navigation import check
from .ordering import read
from .sheets import EVENTS
from .vision import PUBLIC

GRADE = "8ee1e43983e7360cb87ebcb2c625c88bc05cc9f6d937ca0b85798efee093d085"
LABELS = PUBLIC / "motion-review.json"
OUTPUT = PUBLIC / "motion-scores.json"


def expand(
    keys: list[tuple[int, int]], ranges: Sequence[Sequence[object]]
) -> dict[tuple[int, int], bool]:
    extra: dict[tuple[int, int], bool] = {}
    for left, right, passed, note in ranges:
        if (
            type(left) is not int
            or type(right) is not int
            or left != len(extra)
            or not left <= right < len(keys)
            or type(passed) is not bool
            or not isinstance(note, str)
            or not note.strip()
        ):
            raise ValueError("invalid motion grades")
        for i in range(left, right + 1):
            extra[keys[i]] = passed
    if len(extra) != len(keys):
        raise ValueError("missing motion grade")
    return extra


def measure(rows: list[Row], key: str, grades: dict[tuple[int, int], bool], size: int) -> Row:
    hits: list[int] = []
    near: list[int] = []
    exact: list[int] = []
    points: list[int] = []
    for r in rows:
        arm = r["arms"][key]
        times = arm["times"]
        if (
            not 0 < len(times) <= (18 if key.endswith("-replay") else 6)
            or times != sorted(set(times))
            or not set(arm["exact"]) <= set(times)
            or any(type(t) is not int or t % 125 or not 0 <= t < 125 * size for t in times)
        ):
            raise ValueError("invalid view reference")
        points.extend(times)
        j = r["ref"]
        if not r["visible"]:
            if arm["near"] or arm["exact"]:
                raise ValueError("hidden-action credit")
            continue
        if arm["near"]:
            near.append(j)
        if arm["exact"]:
            exact.append(j)
        if any(grades[j, t] for t in arm["exact"]):
            hits.append(j)
    n = sum(r["visible"] for r in rows)
    extras = sum(r["ref"] is None for r in rows)
    counts = dict(
        mentions=len(rows),
        visible=n,
        hidden=len(rows) - extras - n,
        extras=extras,
        positions=len(points),
        distinct=len(set(points)),
        exact=len(exact),
        joint=len(hits),
        near=len(near),
        invalid=0,
    )
    return dict(
        counts=counts,
        joint=hits,
        exact=exact,
        near=near,
        missed=[r["ref"] for r in rows if r["visible"] and r["ref"] not in hits],
    )


def score() -> Row:
    for path, digest in (
        (PUBLIC / "motion-protocol.md", PROTOCOL),
        (OUT, EVENTS),
        (REVIEW, GRADING),
        (LABELS, GRADE),
    ):
        check(path, digest)
    labels = read(LABELS)
    check(SCHEDULE, labels["schedule"])
    check(REVIEWED, labels["inventory"])
    schedule = read(SCHEDULE)
    cases = read(REVIEWED)
    if (
        labels["origin"] != "provisional-ai"
        or cases["schedule"] != labels["schedule"]
        or schedule["prior"] != GRADING
        or schedule["protocol"] != PROTOCOL
    ):
        raise ValueError("mismatched motion inputs")
    review = read(REVIEW)
    check(INVENTORY, review["inventory"])
    summary: dict[str, Counter[str]] = {}
    recordings: Row = {}
    for name in DEV:
        nav = read(OUT)["recordings"][name]["navigation"]
        known = evidence(name, nav, read(INVENTORY)["recordings"][name], review["recordings"][name])
        record = schedule["recordings"][name]
        keys = fresh(name, record)
        if [(c["ref"], c["at"]) for c in cases["recordings"][name]] != keys:
            raise ValueError("displaced review")
        known.update(expand(keys, labels["recordings"][name]))
        results: Row = {}
        for suffix in ("", "-replay"):
            for arm in ARMS:
                key = arm + suffix
                now = measure(record["rows"], key, known, record["count"])
                results[key] = now
                before = results["adaptive" + suffix]
                for metric in ("joint", "exact", "near"):
                    now["lost_" + metric] = sorted(set(before[metric]) - set(now[metric]))
                    now["gained_" + metric] = sorted(set(now[metric]) - set(before[metric]))
                if suffix:
                    if not set(results[arm]["joint"]) <= set(now["joint"]):
                        raise ValueError("lost replay anchor")
                    now["extra_vs_still"] = sorted(set(now["joint"]) - set(results[arm]["joint"]))
                summary.setdefault(key, Counter()).update(now["counts"])
        recordings[name] = results
        print(
            name,
            "joint /",
            results["adaptive"]["counts"]["visible"],
            [(k, len(r["joint"]), r["lost_joint"], r["gained_joint"]) for k, r in results.items()],
        )
    for k, t in summary.items():
        if (t["mentions"], t["visible"], t["hidden"], t["extras"]) != (43, 31, 10, 2):
            raise ValueError("changed denominator")
        print(k, dict(t))
    return dict(
        grades=GRADE,
        origin="provisional-ai",
        totals={k: dict(t) for k, t in summary.items()},
        recordings=recordings,
    )


if __name__ == "__main__":
    write(OUTPUT, score())
