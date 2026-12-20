"""Full temporal grid diagnostic. Reference-informed upper bounds, never learned predictions."""

from collections import Counter

from scripts.rc2.media import DEV

from andaaz.inputs import digest
from andaaz.scoring import Annotation, error_ms
from andaaz.windows import Window

from .events import Row, assigned, sample, write
from .grid import GRADE, GRADING, GRID, PROTOCOL, SCHEDULE, Cells, covered, expand, previous
from .motion_score import OUTPUT as MOTION
from .motion_score import measure
from .navigation import check
from .ordering import read
from .sequence_inputs import operations
from .vision import PUBLIC

MARKS = PUBLIC / "grid-review.json"
OUTPUT = PUBLIC / "grid-scores.json"
REVIEW_DIGEST = "2fee0cde9591be1614e09ec177187ce5ee73c6457f030b1a82c1c5aeecd2d536"
CONTROL_DIGEST = "ac5f7fb33be1f4449dc6bc4f28a87a330f0590d2ab889d768e38e8b557be2cd4"


def combine(
    previous: Cells,
    expected: list[tuple[int, int]],
    records: list[Row],
    groups: list[list[object]],
) -> Cells:
    if not previous.keys() <= set(expected) or len(expected) != len(set(expected)):
        raise ValueError("inconsistent previous judgments")
    fresh = [k for k in expected if k not in previous]
    if [(c["ref"], c["at"]) for c in records] != fresh:
        raise ValueError("unmatched review images")
    for start, end, _, _ in groups:
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start <= end < len(fresh)
            or fresh[start][0] != fresh[end][0]
        ):
            raise ValueError("range crosses actions")
    return previous | expand(fresh, groups)


def grades(name: str) -> Cells:
    check(MARKS, REVIEW_DIGEST)
    marks = read(MARKS)
    check(GRID, marks["inventory"])
    inventory = read(GRID)
    old, prior = previous(name)
    s = sample(name)
    seen = inventory["recordings"][name]
    universe = covered(s.ticks, s.refs)
    if (
        (inventory["protocol"], inventory["earlier"], inventory["more"])
        != (PROTOCOL, GRADING, GRADE)
        or marks["origin"] != "provisional-ai"
        or seen["proxy"] != s.proxy
        or seen["prior"] != len(old)
        or tuple(marks["recordings"]) != DEV
        or tuple(inventory["recordings"]) != DEV
    ):
        raise ValueError("wrong grid")
    hashes: dict[int, str] = {}
    for (_, t), h in [
        *prior.items(),
        *[((c["ref"], c["at"]), c["rgb_sha256"]) for c in seen["cells"]],
    ]:
        if h != hashes.setdefault(t, h):
            raise ValueError("shared image disagreement")
    if seen["unique"] != len(hashes):
        raise ValueError("distinct image count changed")
    return combine(old, universe, seen["cells"], marks["recordings"][name])


def reach(j: int, ref: Annotation, window: Window, ticks: tuple[int, ...], all_cells: Cells) -> Row:
    if not ref.targets:
        raise ValueError("no visual target")
    exact = [t for t in ticks if error_ms(t, ref) == 0]
    passed = [t for t in exact if all_cells[j, t]]
    in_window = [t for t in passed if window.start_ms <= t < window.stop_ms]
    return dict(
        reference=j,
        word=window.word,
        cells=len(exact),
        within=sum(window.start_ms <= t < window.stop_ms for t in exact),
        relevant=passed,
        available=in_window,
        cause="no_tick"
        if not exact
        else "no_relevant_image"
        if not passed
        else "window"
        if not in_window
        else "reachable",
    )


def evaluate(name: str) -> Row:
    all_cells = grades(name)
    source = sample(name)
    ops = operations(name)
    lookup = {word: j for j, word in assigned(source, tuple(o.event for o in ops)).items()}
    history = read(SCHEDULE)["recordings"][name]
    check(MOTION, CONTROL_DIGEST)
    controls = read(MOTION)["recordings"][name]
    if len(lookup) != len(source.refs) or history["proxy"] != source.proxy:
        raise ValueError("changed operation map")
    cases: list[Row] = []
    tally = Counter[str]()
    for op, r in zip(ops, history["rows"], strict=True):
        tally["proposed"] += 1
        w = op.window
        j = lookup.get(w.word)
        if r["word"] != w.word or r["ref"] != j or tuple(r["arms"]["adaptive"]["times"]) != w.times:
            raise ValueError("changed operation")
        if j is None or not source.refs[j].targets:
            flag = "extra" if j is None else "hidden"
            tally[flag] += 1
            cases.append(dict(reference=j, word=w.word, cause=flag))
            continue
        item = reach(j, source.refs[j], w, source.ticks, all_cells)
        hits: list[str] = []
        item["hits"] = hits
        for arm, views in r["arms"].items():
            if not all(w.start_ms <= t < w.stop_ms for t in views["times"]):
                raise ValueError("candidate outside action window")
            if set(views["times"]) & set(item["available"]):
                hits.append(arm)
                tally[arm] += 1
        tally["visible"] += 1
        tally["cells"] += item["cells"]
        tally["full"] += int(bool(item["relevant"]))
        tally[item["cause"]] += 1
        cases.append(item)
    measured = {
        arm: measure(history["rows"], arm, all_cells, len(source.ticks)) for arm in controls
    }
    for arm, prior in controls.items():
        counts = measured[arm]
        base = measured["adaptive-replay" if arm.endswith("-replay") else "adaptive"]
        for key in ("joint", "exact", "near"):
            counts["lost_" + key] = sorted(set(base[key]) - set(counts[key]))
            counts["gained_" + key] = sorted(set(counts[key]) - set(base[key]))
        if arm.endswith("-replay"):
            singles = measured[arm.removesuffix("-replay")]["joint"]
            counts["extra_vs_still"] = sorted(set(counts["joint"]) - set(singles))
        if counts != prior or tally[arm] != counts["counts"]["joint"]:
            raise ValueError("changed control")
    print(name, dict(tally))
    return dict(counts=tally, cases=cases)


def score() -> None:
    details = {name: evaluate(name) for name in DEV}
    totals = Counter[str]()
    for record in details.values():
        totals.update(record["counts"])
    if tuple(totals[k] for k in ("proposed", "visible", "hidden", "extra", "cells")) != (
        43,
        31,
        10,
        2,
        730,
    ):
        raise ValueError("incomplete evaluation")
    print("All", dict(totals))
    write(
        OUTPUT,
        dict(origin="provisional-ai", review=digest(MARKS), recordings=details, totals=totals),
    )


if __name__ == "__main__":
    score()
