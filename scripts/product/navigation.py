"""Equal-cost speech navigation on locked development clocks. No inference entry point."""

import json
import sys
from collections import Counter
from dataclasses import astuple, dataclass
from fractions import Fraction
from itertools import pairwise
from pathlib import Path

from scripts.rc2.media import BASE, DEV, DOCS, fixed
from scripts.rc2.profile import recording

from andaaz.alignment import unique_fields
from andaaz.cache import fingerprint
from andaaz.evidence import MAX_CUES
from andaaz.inputs import digest
from andaaz.media import VIDEO, decoded_times
from andaaz.scoring import SLACK

from .anchors import GRADES, Row, encode, grade
from .grouping import group
from .losses import TRIAL
from .ordering import read, save
from .vision import PUBLIC

CLOCKS = PUBLIC / "navigation-clocks.json"
RESULTS = PUBLIC / "navigation-results.json"
PROTOCOL = "94ad2426a263c2f6d4020e5faad775130d2dabf19f105023d17a56ca25127ecf"
ANCHORS = "4f1c0a0565e22a1f482e989fdd96405e5e88addae4588e7ab74584c2ab5719e3"
GROUPING = "8a9e439d19834373c1b73e0f30d479f696e2d38da68254d1ed3ddec44e430250"
LOCK = "ff05da24d9d5ee14db435e4c7009e51296c05267ef69856cb76710b3e20f19c3"
DEVELOPMENT = "e689131b536daf6d20cee90bdeaa271e07e2d10ecf1acc04df6c935de8675243"
GRID = 125
PRIOR = "342378e14d8e38872f10d41556fe98158f3f1da5036fc0a529cc28f6948a2495"
SNAPSHOT = "1060b850a7ebb4adb5c1a5895294ce2cd5d1ae23745551dce419a6a23cd199c4"
POLICIES = ("triples", "spread", "spread_first")
Schedule = dict[int, tuple[int, ...]]


def check(path: Path, expected: str) -> None:
    if path.is_symlink() or digest(path) != expected:
        raise ValueError(f"changed navigation input {path.name}")


@dataclass(frozen=True)
class Marker:
    word: int
    line: int
    start: int
    end: int
    left: int
    right: int
    clause: bool


def validate(markers: list[Marker], duration: int) -> None:
    if not markers or not 0 < duration <= 180_000:
        raise ValueError("missing development clock")
    for m in markers:
        if not (min(m.word, m.line) >= 0 and 0 <= m.left <= m.start < m.end <= m.right <= duration):
            raise ValueError("invalid word or parent clock")
    for a, b in pairwise(markers):
        same = a.left == b.left and a.right == b.right
        if not (
            a.word < b.word
            and a.end <= b.start
            and ((a.line == b.line and same) or (a.line < b.line and a.right <= b.left))
        ):
            raise ValueError("inconsistent word order or line")


def prepare() -> Row:
    """Read only the development media and existing locked decodes. Retain no words or pictures."""
    check(PUBLIC / "navigation-protocol.md", PROTOCOL)
    check(PUBLIC / "anchor-inputs.json", ANCHORS)
    check(PUBLIC / "grouping.json", GROUPING)
    check(DOCS / "development.json", DEVELOPMENT)
    check(DOCS / "rc1-lock.json", LOCK)
    locked = read(PUBLIC / "anchor-inputs.json")
    subset = json.loads((PUBLIC / "grouping.json").read_bytes(), object_pairs_hook=unique_fields)[0]
    if (
        locked["grades"] != GRADES
        or tuple(locked["clips"]) != DEV
        or subset["strategy"] != "clause"
    ):
        raise ValueError("index identity changed")
    clips: Row = {}
    for name, row in zip(DEV, subset["rows"], strict=True):
        raw = recording(name)
        expected = fixed(name).identity
        src = BASE / name / VIDEO
        check(src, expected.video)
        ticks = sorted(t for t in decoded_times(src, raw.length_ms) if t % GRID == 0)
        if ticks != list(range(0, raw.length_ms, GRID)):
            raise ValueError("incomplete proxy tick grid")
        words = [w.text.strip() for s in raw.segments for w in s.words]
        eligible = encode(raw, "lexicon")[1]
        clause = group(words, tuple(eligible), "clause")
        index = locked["clips"][name]
        if (
            index["source"] != raw.source_sha256
            or index["words"] != len(words)
            or list(eligible) != index["modes"]["lexicon"]["eligible"]
            or row["clip"] != name
            or list(clause) != row["selected"]
        ):
            raise ValueError("unrecognized speech index")
        markers: list[Marker] = []
        word = 0
        for line, seg in enumerate(raw.segments):
            left, right = round(seg.start * 1000), round(seg.end * 1000)
            for _ in seg.words:
                if word in eligible:
                    markers.append(Marker(word, line, *eligible[word], left, right, word in clause))
                word += 1
        validate(markers, raw.length_ms)
        clips[name] = dict(
            source=expected.source,
            proxy=expected.video,
            length_ms=raw.length_ms,
            ticks=len(ticks),
            ticks_digest=fingerprint(ticks),
            rows=[list(astuple(m)) for m in markers],
        )
        print(name, len(ticks), "decoded ticks", len(markers), "markers", len(clause), "clause")
    return dict(
        protocol=PROTOCOL,
        development=DEVELOPMENT,
        asr=LOCK,
        index=ANCHORS,
        grouping=GROUPING,
        columns=list(Marker.__annotations__),
        recordings=clips,
    )


def positions(values: range, count: int, *, first: bool = False) -> tuple[int, ...]:
    """Partition a sequence into contiguous bins and prefer the earlier of tied centers."""
    result: list[int] = []
    for k in range(count):
        part = values[k * len(values) // count : (k + 1) * len(values) // count]
        if part:
            result.append(part[0 if first else (len(part) - 1) // 2])
    return tuple(result)


def window(markers: list[Marker], j: int) -> range:
    m = markers[j]
    stop = min(m.right, m.start + 4000)
    if j + 1 < len(markers) and markers[j + 1].line == m.line:
        stop = min(stop, markers[j + 1].start)
    return range((m.start + GRID - 1) // GRID * GRID, stop, GRID)


def schedule(markers: list[Marker], budget: int, policy: str) -> Schedule:
    """A disjoint schedule, computed without labels, model results or recording IDs."""
    if not markers or policy not in POLICIES or not 0 <= budget <= 3 * MAX_CUES:
        raise ValueError("invalid navigation request")
    validate(markers, markers[-1].right)
    windows = [window(markers, j) for j in range(len(markers))]
    durations = [w.stop - m.start for w, m in zip(windows, markers, strict=True)]

    allocation = [0] * len(markers)
    if policy == "triples":
        for i in range(min(len(markers), budget // 3)):
            allocation[i] = 3
    elif budget < len(markers):
        for i in positions(range(len(markers)), budget):
            allocation[i] = 1
    else:
        allocation = [int(bool(w)) for w in windows]
        for _ in range(budget - sum(allocation)):
            room = [i for i, w in enumerate(windows) if allocation[i] < min(3, len(w))]
            if not room:
                break
            best = max(room, key=lambda i: Fraction(durations[i], allocation[i]))
            allocation[best] += 1

    return {
        m.word: positions(w, n, first=policy == "spread_first")
        for m, w, n in zip(markers, windows, allocation, strict=True)
    }


def match(markers: list[Marker], groups: list[list[int]], cases: list[Row]) -> dict[int, Marker]:
    if len(groups) != len(cases) or not all(groups):
        raise ValueError("incomplete operation groups")
    by_id = {m.word: m for m in markers}
    eligible = {m.word: (m.start, m.end) for m in markers}
    pairs, _ = grade(groups, eligible, tuple(eligible))
    found: dict[int, Marker] = {}
    for j, case in enumerate(cases):
        if case["reference"] != j:
            raise ValueError("changed operation order")
        left, right = case["speech_ms"]
        if j in pairs:
            m = by_id[pairs[j]]
            if m.start < right and m.end > left:
                found[j] = m
    return found


def overlap(start: int, end: int, intervals: list[list[int]]) -> int:
    """Longest continuous intersection in milliseconds. Never sum disjoint glimpses."""
    return max((max(0, min(end, b) - max(start, a)) for a, b in intervals), default=0)


def replay(markers: list[Marker], matched: dict[int, Marker], cases: list[Row]) -> Row:
    counts: Counter[str] = Counter(
        markers=len(markers),
        line_ms=sum(m.right - m.left for m in markers),
        word_ms=sum(m.right - m.start for m in markers),
        matched=len(matched),
    )
    details: list[Row] = []
    for j, case in enumerate(cases):
        m = matched.get(j)
        targets = case["target_ms"]
        counts["references"] += 1
        counts["visible" if targets else "hidden"] += 1
        if m:
            counts["visible_matched" if targets else "hidden_matched"] += 1
        detail: Row = dict(reference=j, word=m.word if m else None, visible=bool(targets))
        for key in ("line", "word"):
            duration = (
                overlap(m.left if key == "line" else m.start, m.right, targets)
                if m and targets
                else None
            )
            detail[key + "_overlap_ms"] = duration
            counts[key + "_any"] += int(bool(duration))
            counts[key + "_500"] += int((duration or 0) >= 500)
        details.append(detail)
    return dict(counts=dict(counts), cases=details)


def evaluate(
    markers: list[Marker], plan: Schedule, matched: dict[int, Marker], cases: list[Row], budget: int
) -> Row:
    """Freeze word ownership before crediting any covered interval."""
    owners = {m.word for m in matched.values()}
    scheduled = {i for i, points in plan.items() if points}
    used = sum(map(len, plan.values()))
    if tuple(plan) != tuple(m.word for m in markers) or not owners.issubset(plan):
        raise ValueError("word inventory changed")
    invalid = sum(t not in window(markers, j) for j, m in enumerate(markers) for t in plan[m.word])
    repeated = used - len({t for points in plan.values() for t in points})
    if (
        invalid
        or repeated
        or used > budget
        or any(len(p) > 3 or p != tuple(sorted(p)) for p in plan.values())
    ):
        raise ValueError("invalid or repeated ticks")
    counts: Counter[str] = Counter(
        markers=len(plan),
        matched=len(matched),
        scheduled=len(scheduled),
        scheduled_matched=len(scheduled & owners),
        slots=budget,
        used=used,
        extra=len(plan) - len(owners),
        unscheduled=len(plan) - len(scheduled),
        scheduled_extra=len(scheduled - owners),
        unused=budget - used,
        invalid=invalid,
        repeated=repeated,
    )
    rows: list[Row] = []
    for j, case in enumerate(cases):
        m = matched.get(j)
        points = plan[m.word] if m else ()
        targets = case["target_ms"]
        kind = "visible" if targets else "hidden"
        counts["references"] += 1
        counts[kind] += 1
        counts[kind + "_matched"] += int(m is not None)
        counts[kind + "_scheduled"] += int(bool(points))
        error = min((max(a - t, t - b + 1, 0) for t in points for a, b in targets), default=None)
        counts["exact"] += int(error == 0)
        counts["near"] += int(error is not None and error <= SLACK)
        rows.append(
            dict(
                reference=j,
                word=m.word if m else None,
                visible=bool(targets),
                scheduled=bool(points),
                error_ms=error,
            )
        )
    return dict(
        counts=dict(counts),
        slots_ms={str(i): list(p) for i, p in plan.items()},
        extras=sorted(plan.keys() - owners),
        cases=rows,
    )


def paired(before: set[str], after: set[str]) -> Row:
    return dict(
        kept=sorted(before & after), gained=sorted(after - before), lost=sorted(before - after)
    )


def compare(arms: Row, *, near: bool = False) -> Row:
    def hits(policy: str) -> set[str]:
        return {
            f"{name}/{case['reference']}"
            for name in DEV
            for case in arms[policy]["recordings"][name]["cases"]
            if case["error_ms"] is not None and case["error_ms"] <= (SLACK if near else 0)
        }

    return paired(hits("triples"), hits("spread"))


def summarize(data: Row) -> Row:
    counts: Counter[str] = Counter()
    for row in data.values():
        counts.update(row["counts"])
    return dict(counts=dict(counts), recordings=data)


def recount() -> Row:
    locks = {
        PUBLIC / "navigation-protocol.md": PROTOCOL,
        CLOCKS: SNAPSHOT,
        PUBLIC / "anchor-grades.json": GRADES,
        DOCS / "trial-inputs.json": PRIOR,
        DOCS / "trial-results.json": TRIAL,
    }
    for path, expected in locks.items():
        check(path, expected)
    clocks = read(CLOCKS)["recordings"]
    trial = read(DOCS / "trial-results.json")
    original = read(DOCS / "trial-inputs.json")
    grades = read(PUBLIC / "anchor-grades.json")["recordings"]
    if (
        any(tuple(data) != DEV for data in (clocks, trial, grades))
        or MAX_CUES != 9
        or SLACK != 2000
    ):
        raise ValueError("navigation comparison changed")
    variants: Row = {}
    context: Row = {}
    for name in DEV:
        record = clocks[name]
        length = record["length_ms"]
        all_words = [Marker(*row) for row in record["rows"]]
        validate(all_words, length)
        ticks = list(range(0, length, GRID))
        if record["ticks"] != len(ticks) or record["ticks_digest"] != fingerprint(ticks):
            raise ValueError("clock no longer agrees with decoded ticks")
        previous = original[name]
        if record["source"] != previous["source"] or any(
            len(p["times"]) != 3 for p in previous["samples"]
        ):
            raise ValueError("original slot inventory changed")
        limits = {"primary": len(previous["samples"]) * 3, "ceiling": MAX_CUES * 3}
        cases = trial[name]["cases"]
        for mode, markers in (("full", all_words), ("clause", [m for m in all_words if m.clause])):
            # Assign owners once per fixed index. Unscheduled words still own their references.
            matched = match(markers, grades[name], cases)
            if mode == "full":
                context[name] = replay(markers, matched, cases)
            for label, budget in limits.items():
                group_id = f"{label}_{mode}"
                for policy in POLICIES:
                    plan = schedule(markers, budget, policy)
                    row = evaluate(markers, plan, matched, cases, budget)
                    variants.setdefault(group_id, {}).setdefault(policy, {})[name] = row
    output: Row = {}
    for key, arms in variants.items():
        summary = {arm: summarize(arms[arm]) for arm in POLICIES}
        output[key] = dict(arms=summary, exact=compare(summary), near=compare(summary, near=True))

    primary = output["primary_full"]
    original_counts = primary["arms"]["triples"]["counts"]
    spread = primary["arms"]["spread"]["counts"]
    accept = (
        spread["exact"] > original_counts["exact"]
        and not primary["exact"]["lost"]
        and spread["near"] >= original_counts["near"]
        and not spread["invalid"]
        and not spread["repeated"]
    )
    playback = summarize(context)
    for ms in (1, 500):
        hits = [
            {
                f"{n}/{row['reference']}"
                for n in DEV
                for row in context[n]["cases"]
                if (row[key + "_overlap_ms"] or 0) >= ms
            }
            for key in ("line", "word")
        ]
        if not hits[1] <= hits[0]:
            raise ValueError("word playback exceeds parent interval")
        playback[f"paired_{ms}ms"] = paired(hits[0], hits[1])
    return dict(
        scope="Development only. Provisional AI-assisted labels. Timing availability only.",
        inputs={p.name: sha for p, sha in locks.items()},
        variants=output,
        replay=playback,
        spread_for_independent_study=accept,
        word_only=not (playback["paired_1ms"]["lost"] or playback["paired_500ms"]["lost"]),
    )


def main() -> None:
    if sys.argv[1:] == ["clocks"]:
        save(CLOCKS, prepare())
        print("clock digest", digest(CLOCKS))
    elif sys.argv[1:] == ["score"]:
        result = recount()
        save(RESULTS, result)
        for key, variant in result["variants"].items():
            for policy, arm in variant["arms"].items():
                c = arm["counts"]
                print(
                    key,
                    policy,
                    f"slots {c['used']}/{c['slots']} scheduled {c['scheduled']} "
                    f"matched {c['scheduled_matched']} visible {c['visible_scheduled']} "
                    f"exact {c['exact']} near {c['near']} of {c['visible']}",
                )
            print(key, "lost exact", variant["exact"]["lost"], "lost near", variant["near"]["lost"])
        print("replay", result["replay"]["counts"])
        print(
            "spread for study",
            result["spread_for_independent_study"],
            "word only",
            result["word_only"],
        )
        print("result digest", digest(RESULTS))
    else:
        raise SystemExit("expected clocks or score")


if __name__ == "__main__":
    main()
