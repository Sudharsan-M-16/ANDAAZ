"""Hold speech clocks and frame plans constant while changing the speech index."""

import resource
from collections import Counter
from time import perf_counter_ns

from scripts.rc2.media import DEV

from andaaz.discovery import discover
from andaaz.operations import ARMS, build, classify

from .events import OUT, Row, counts, coverage, pointers, sample, write
from .navigation import check
from .ordering import read
from .sheets import EVENTS
from .vision import PUBLIC

PROTOCOL = "f62b3c4b1dab69ad180cf5ed385c8ae8d7344a84573f439819a5b42f5f175ae2"


def main() -> None:
    check(PUBLIC / "operation-protocol.md", PROTOCOL)
    check(OUT, EVENTS)
    baseline = read(OUT)["recordings"]
    total = {a: Counter[str]() for a in ARMS}
    results: Row = {}
    for name in DEV:
        s = sample(name)
        start = perf_counter_ns()
        index = build(s.lines, s.clocks, s.ticks, s.length, s.proxy)
        print(name, "full index µs", (perf_counter_ns() - start) // 1000)
        index.verify(s.lines, s.clocks, s.ticks, s.length, s.proxy)
        previous = baseline[name]
        control = previous["speech"]["complete"]
        anchor = discover(s.lines, s.clocks).events
        records: Row = {}
        for arm in ARMS:
            start = perf_counter_ns()
            pairs = classify(s.lines, s.clocks, anchor, arm)
            work = (perf_counter_ns() - start) // 1000
            events = tuple(e for e, _ in pairs)
            metric = pointers(s, events)
            if (arm == "base" and metric != control) or (
                arm == "combined" and events != tuple(r.event for r in index.items)
            ):
                raise ValueError("study and runtime differ")
            match = metric["matches"]
            lost = [j for j, w in enumerate(control["matches"]) if w is not None and w != match[j]]
            gained = [
                j for j, w in enumerate(control["matches"]) if w is None and match[j] is not None
            ]
            delta = metric["tp"] * len(control["words"]) - control["tp"] * len(events)
            records[arm] = dict(
                **metric,
                scope=[scope for _, scope in pairs],
                lost=lost,
                gained=gained,
                no_regression=not lost and delta >= 0,
            )
            print(
                name,
                arm,
                "TP/FP/FN",
                metric["tp"],
                metric["fp"],
                metric["fn"],
                "lost",
                lost,
                "gain",
                gained,
                "classifier µs",
                work,
            )
            total[arm].update({k: metric[k] for k in ("tp", "fp", "fn")})
        nav = coverage(
            s, tuple(item.event for item in index.items), tuple(item.window for item in index.items)
        )
        before = previous["navigation"]["adaptive6"]
        plans = {w["word"]: w for w in before["windows"]}
        for item in index.items:
            if (
                item.event.word in plans
                and item.window.model_dump(mode="json") != plans[item.event.word]
            ):
                raise ValueError("earlier plan shifted")
        if [c["exact"] for c in before["cases"]] != [c["exact"] for c in nav["cases"]]:
            raise ValueError("reviewed candidate set changed")
        results[name] = dict(arms=records, navigation=nav["counts"])
    summary: Row = {}
    for arm, t in total.items():
        summary[arm] = counts(t["tp"], t["tp"] + t["fp"], t["tp"] + t["fn"])
        print(
            arm,
            summary[arm],
            "no regression",
            all(r["arms"][arm]["no_regression"] for r in results.values()),
        )
    print("peak process KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, "model calls 0")
    write(
        PUBLIC / "operation-scores.json",
        dict(
            origin="provisional-ai",
            baseline=EVENTS,
            protocol=PROTOCOL,
            recordings=results,
            summary=summary,
        ),
    )


if __name__ == "__main__":
    main()
