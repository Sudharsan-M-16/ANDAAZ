"""Frozen development-only comparison of complete speech discovery and candidate timelines."""

import json
import resource
from collections import Counter
from dataclasses import dataclass
from itertools import chain
from pathlib import Path
from time import perf_counter_ns
from typing import Any

from scripts.rc2.media import BASE, DEV, DOCS, fixed, once, references
from scripts.rc2.profile import recording

from andaaz.cache import fingerprint
from andaaz.contracts import Utterance
from andaaz.discovery import Clocks, Event, Lines, discover, mentions
from andaaz.evidence import MAX_CUES
from andaaz.inputs import digest
from andaaz.locate import Word
from andaaz.media import VIDEO
from andaaz.scoring import SLACK, Annotation, error_ms
from andaaz.windows import POLICIES, Window, retrieve

from .anchors import frozen, grade
from .navigation import CLOCKS, DEVELOPMENT, SNAPSHOT, check
from .ordering import read
from .vision import PUBLIC

PROTOCOL = "81f7035b238d9a4b380352def7e734c1e709b1c6e6a583c653e8820569e53493"
OUT = PUBLIC / "events.json"
type Row = dict[str, Any]


@dataclass(frozen=True)
class Sample:
    name: str
    lines: Lines
    clocks: Clocks
    ticks: tuple[int, ...]
    length: int
    proxy: str
    groups: list[list[int]]
    refs: tuple[Annotation, ...]


def sample(name: str) -> Sample:
    """Use prior decoded-clock receipts only if the same video bytes and time grid still match."""
    if name not in DEV:
        raise ValueError("out of development scope")
    check(CLOCKS, SNAPSHOT)
    check(DOCS / "development.json", DEVELOPMENT)
    locked = read(CLOCKS)["recordings"][name]
    raw = recording(name)
    meta = fixed(name).identity
    check(BASE / name / VIDEO, meta.video)
    ticks = tuple(range(0, raw.length_ms, 125))
    if (meta.source, meta.video, raw.length_ms, fingerprint(ticks)) != (
        locked["source"],
        locked["proxy"],
        locked["length_ms"],
        locked["ticks_digest"],
    ):
        raise ValueError("wrong recording identity")
    lines = tuple(
        Utterance(start_ms=round(s.start * 1000), end_ms=round(s.end * 1000), text=s.text.strip())
        for s in raw.segments
    )
    clocks = tuple(
        tuple(Word.model_validate(w.model_dump()) for w in s.words) for s in raw.segments
    )
    return Sample(
        name, lines, clocks, ticks, raw.length_ms, meta.video, frozen()[name], references(name).rows
    )


def assigned(s: Sample, events: tuple[Event, ...]) -> dict[int, int]:
    eligible = {e.word: (e.at_ms, e.end_ms) for e in events}
    first, _ = grade(s.groups, eligible, tuple(e.word for e in events))
    return {
        j: w
        for j, w in first.items()
        if eligible[w][0] < s.refs[j].end and eligible[w][1] > s.refs[j].start
    }


def counts(tp: int, proposed: int, refs: int) -> Row:
    return dict(
        tp=tp,
        fp=proposed - tp,
        fn=refs - tp,
        precision=[tp, proposed],
        recall=[tp, refs],
        f1=[2 * tp, proposed + refs],
    )


def pointers(s: Sample, events: tuple[Event, ...]) -> Row:
    found = assigned(s, events)
    return dict(
        **counts(len(found), len(events), len(s.refs)),
        words=[e.word for e in events],
        matches=[found.get(j) for j in range(len(s.refs))],
        extras=[e.word for e in events if e.word not in found.values()],
    )


def coverage(s: Sample, events: tuple[Event, ...], windows: tuple[Window, ...]) -> Row:
    found = assigned(s, events)
    lookup = {r.word: r for r in windows}
    if [r.word for r in windows] != [e.word for e in events] or len(lookup) != len(events):
        raise ValueError("broken proposal link")
    allowed = set(s.ticks)
    times = [t for window in windows for t in window.times]
    if not set(times) <= allowed:
        raise ValueError("non-source frame")
    result: Counter[str] = Counter(
        positions=len(times),
        distinct=len(set(times)),
        reused=len(times) - len(set(times)),
        outside=sum(len(r.outside_line) for r in windows),
        invalid=0,
        visible=0,
        hidden=0,
        reachable=0,
        exact=0,
        near=0,
        matched_hidden=0,
    )
    details: list[Row] = []
    for j, ref in enumerate(s.refs):
        word = found.get(j)
        w = lookup.get(word) if word is not None else None
        exact = [] if not w or not ref.targets else [t for t in w.times if error_ms(t, ref) == 0]
        near = bool(ref.targets and w and any(error_ms(t, ref) <= SLACK for t in w.times))
        possible = bool(
            ref.targets
            and w
            and any(w.start_ms <= t < w.stop_ms and error_ms(t, ref) == 0 for t in s.ticks)
        )
        result["visible" if ref.targets else "hidden"] += 1
        result["matched_hidden"] += int(w is not None and not ref.targets)
        result["reachable"] += int(possible)
        result["exact"] += int(bool(exact))
        result["near"] += int(near)
        details.append(
            dict(
                ref=j,
                word=word,
                visible=bool(ref.targets),
                reachable=possible,
                exact=exact,
                near=near,
            )
        )
    return dict(counts=dict(result), cases=details, windows=[w.model_dump() for w in windows])


def measure(s: Sample) -> Row:
    start = perf_counter_ns()
    index = discover(s.lines, s.clocks)
    work = perf_counter_ns() - start
    page = index.pages()[0]
    events = tuple(chain.from_iterable(index.pages()))
    all_words = mentions(s.lines, s.clocks)
    prior = read(CLOCKS)["recordings"][s.name]["rows"]
    for rows, want in [(events, [r for r in prior if r[-1]]), (all_words, prior)]:
        if [[e.word, e.line, e.at_ms, e.end_ms] for e in rows] != [r[:4] for r in want]:
            raise ValueError("non-comparable word clocks")
    if events != index.events or page != events[:MAX_CUES] or index.unindexed:
        raise ValueError("paging regression")
    options = dict(first_page=page, complete=events, lexical=all_words)
    speech = {key: pointers(s, rows) for key, rows in options.items()}
    print(s.name, "discovery_us", work // 1000, "pages", list(map(len, index.pages())))
    nav: Row = {}
    for key, rows in options.items():
        p = speech[key]
        print(s.name, key, "TP/FP/FN", p["tp"], p["fp"], p["fn"])
        if key == "lexical":
            continue
        for policy in POLICIES:
            if key == "first_page" and policy != "local3":
                continue
            start = perf_counter_ns()
            windows = retrieve(s.lines, rows, s.ticks, s.length, policy)
            elapsed = (perf_counter_ns() - start) // 1000
            result = coverage(s, rows, windows)
            title = policy if key == "complete" else "first_page"
            nav[title] = result
            c = result["counts"]
            print(
                s.name,
                title,
                "reachable/exact/near/visible",
                c["reachable"],
                c["exact"],
                c["near"],
                c["visible"],
                "positions",
                c["positions"],
                "us",
                elapsed,
            )
    return dict(
        source=fixed(s.name).identity.source,
        proxy=s.proxy,
        words=index.input_sha256,
        speech=speech,
        navigation=nav,
    )


def summarize(records: Row) -> Row:
    speech: Row = {}
    for key in ("first_page", "complete", "lexical"):
        proposals = [r["speech"][key] for r in records.values()]
        speech[key] = counts(
            sum(p["tp"] for p in proposals),
            sum(len(p["words"]) for p in proposals),
            sum(len(p["matches"]) for p in proposals),
        )
    navigation: Row = {}
    for key in ("first_page", *POLICIES):
        total: Counter[str] = Counter()
        changes: Row = {}
        for name, r in records.items():
            nav = r["navigation"]
            total.update(nav[key]["counts"])
            for metric in ("exact", "near"):
                for old, new in zip(nav["local3"]["cases"], nav[key]["cases"], strict=True):
                    if bool(old[metric]) != bool(new[metric]):
                        kind = "gained" if new[metric] else "lost"
                        changes.setdefault(metric + "_" + kind, []).append([name, new["ref"]])
        navigation[key] = dict(counts=dict(total), compared_with_local3=changes)
    return dict(speech=speech, navigation=navigation)


def write(path: Path, payload: Row) -> None:
    once(
        path, json.dumps(payload, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n"
    )
    print("replay digest", digest(path))


def main() -> None:
    check(PUBLIC / "event-protocol.md", PROTOCOL)
    records = {name: measure(sample(name)) for name in DEV}
    summary = summarize(records)
    print(json.dumps(summary, sort_keys=True))
    print(
        "peak process RSS KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "model calls 0, cached English development data, provisional grading only",
    )
    write(OUT, dict(protocol=PROTOCOL, clock=SNAPSHOT, summary=summary, recordings=records))


if __name__ == "__main__":
    main()
