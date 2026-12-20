"""Frozen decoder replays, with ablations of supplemental source-line context."""

import json
import resource
from time import perf_counter, process_time

from scripts.rc2.media import BASE, DEV

from andaaz.media import VIDEO
from andaaz.motion import scan
from andaaz.operations import build, extend

from .anchor_transfer import ARCHIVES, BASELINE, RESULTS, compare, inputs, measure, metrics
from .events import Row, sample, write
from .grid_score import grades
from .language import SpeechStudy
from .navigation import check
from .ordering import read
from .vision import PUBLIC

PROTOCOL = "f4075109d7906cf5ffebcc3400736f1ebb1c884e0d86a2e7cef62da24da96658"
PREVIOUS = "6e4e70cabe9354b1598ea1ac1cf71cc9410e6577b4c973cbcc81803b1ac24012"
MODES = ("within", "across", "both")
OUT = PUBLIC / "link-scores.json"


def audit(base: Row, aim: Row) -> Row:
    before = {o["word"]: o for o in base["positions"]}
    after = {o["word"]: o for o in aim["positions"]}
    if len(after) != len(aim["positions"]) or any(after.get(i) != o for i, o in before.items()):
        raise ValueError("displaced candidate")
    changed = compare(base, aim)
    old = [
        None if r["match"] is None else base["positions"][r["match"]]["word"] for r in base["cases"]
    ]
    new = [
        None if r["match"] is None else aim["positions"][r["match"]]["word"] for r in aim["cases"]
    ]
    rebound = [i for i, (a, b) in enumerate(zip(old, new, strict=True)) if a is not None and a != b]
    gained = [
        i for i, (a, b) in enumerate(zip(old, new, strict=True)) if a is None and b is not None
    ]
    if rebound:
        changed["reassigned"] = rebound
    false = [k for k in after if k not in before and k not in new]
    if false:
        changed["new_extras"] = false
    return dict(
        gains=gained, failures=changed, added=[v for k, v in after.items() if k not in before]
    )


def main() -> None:
    start = perf_counter()
    cpu = process_time()
    check(PUBLIC / "link-protocol.md", PROTOCOL)
    check(RESULTS, PREVIOUS)
    original = read(RESULTS)
    engines = {k: SpeechStudy(offline=True, large=k == "large-v3") for k in ARCHIVES}
    records: Row = {}
    okay = {k: True for k in MODES}
    gains = {k: 0 for k in MODES}
    for name in DEV:
        s = sample(name)
        cells = grades(name)
        views = scan(BASE / name / VIDEO, s.proxy, s.length)
        variants: Row = {}
        for variant in (BASELINE, *engines):
            lines, clocks, meta = inputs(s, engines.get(variant), variant)
            base = build(lines, clocks, s.ticks, s.length, s.proxy)
            control = measure(
                s, views, cells, base, lines, clocks, meta, control=variant == BASELINE
            )
            prior = original["recordings"][name]["arms"][variant]
            if json.loads(json.dumps(dict(**control, counts=metrics([control])))) != prior:
                raise ValueError("replay control changed")
            choices: Row = {}
            for mode in MODES:
                updated = extend(
                    base,
                    lines,
                    clocks,
                    s.ticks,
                    s.length,
                    clauses=mode != "across",
                    adjacent=mode != "within",
                )
                outcome = measure(s, views, cells, updated, lines, clocks, meta)
                delta = audit(control, outcome)
                if delta["failures"]:
                    okay[mode] = False
                gains[mode] += len(delta["gains"])
                choices[mode] = dict(index=updated.binding, counts=metrics([outcome]), **delta)
                if delta["added"]:
                    print(
                        name,
                        variant,
                        mode,
                        "gains",
                        delta["gains"],
                        "regressions",
                        delta["failures"],
                        flush=True,
                    )
            variants[variant] = choices
        records[name] = variants
    if any(e.fresh or e.cached != len(DEV) for e in engines.values()):
        raise ValueError("invalid replay")
    eligible = [k for k in MODES if okay[k] and gains[k]]
    print(
        "Control replays",
        len(DEV) * (1 + len(engines)),
        "new model calls 0",
        "recovered across variants",
        gains,
        "eligible",
        eligible,
    )
    write(
        OUT,
        dict(
            protocol=PROTOCOL,
            origin="provisional-ai",
            baseline=PREVIOUS,
            recordings=records,
            eligible=eligible,
        ),
    )
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(
        "Wall and worker and child CPU seconds",
        round(perf_counter() - start, 3),
        round(process_time() - cpu, 3),
        round(child.ru_utime + child.ru_stime, 3),
        "peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        child.ru_maxrss,
    )


if __name__ == "__main__":
    main()
