"""Development replay of one operation index across three previously measured ASR routes."""

import resource
import string
from collections import Counter
from itertools import chain, pairwise
from time import perf_counter, process_time

from scripts.rc2.media import BASE, DEV, fixed
from scripts.rc2.profile import recording

from andaaz.activity import Activity
from andaaz.cache import fingerprint
from andaaz.contracts import Utterance
from andaaz.discovery import Clocks, Event, Lines, indexed
from andaaz.inputs import digest
from andaaz.locate import Word
from andaaz.media import AUDIO, VIDEO
from andaaz.motion import View, bracket, scan
from andaaz.operations import Index, build
from andaaz.scoring import SLACK, Annotation, error_ms
from andaaz.speech import pcm

from .events import Row, Sample, assigned, counts, sample, write
from .grid import Cells
from .grid_score import grades
from .language import SpeechStudy
from .navigation import check
from .ordering import read
from .sequence_inputs import operations
from .vision import PUBLIC

PROTOCOL = "79bca2922e4e0372b8e462f4c228088266b011b035b2ffdffe1af7dc11574069"
ARCHIVES = {
    "small": (
        "language-results.json",
        "910609d4d2d5bba5523764a505a21fc7f580bd97c24d630443f3c452e2b94deb",
    ),
    "large-v3": (
        "large-results.json",
        "cf81816d0a2c572caa1a2fb2b9698ba446a71d7bed9817c04a7694eb279df9d7",
    ),
}
RESULTS = PUBLIC / "anchor-transfer.json"
BASELINE = "small.en"
MODES = ("time", "activity", "replay")


def key(text: str) -> str:
    return text.strip().strip(string.punctuation).lower()


def pair(s: Sample, events: tuple[Event, ...], raw: Clocks) -> list[Row]:
    terms = [key(w.text) for w in chain.from_iterable(s.clocks)]
    heard = tuple(chain.from_iterable(raw))
    if any(a.at_ms > b.at_ms for a, b in pairwise(events)):
        raise ValueError("unordered speech")
    used: set[int] = set()
    rows: list[Row] = []
    for j, (ref, group) in enumerate(zip(s.refs, s.groups, strict=True)):
        allowed = {terms[i] for i in group}
        overlapping = [
            i
            for i, w in enumerate(heard)
            if w.start_ms < w.end_ms
            and key(w.text) in allowed
            and w.start_ms < ref.end
            and w.end_ms > ref.start
        ]
        matches = [
            i
            for i, e in enumerate(events)
            if key(e.term) in allowed and e.at_ms < ref.end and e.end_ms > ref.start
        ]
        chosen = next((i for i in matches if i not in used), None)
        cause = None
        if chosen is not None:
            used.add(chosen)
        elif matches:
            cause = "duplicate_assignment"
        elif not overlapping:
            cause = "missing_word_or_clock"
        else:
            cause = "outside_index"
        rows.append(
            dict(ref=j, visible=bool(ref.targets), overlap=overlapping, match=chosen, miss=cause)
        )
    return rows


def hits(j: int, ref: Annotation, times: tuple[int, ...], cells: Cells) -> Row:
    if not ref.targets or len(times) != len(set(times)):
        raise ValueError("invalid visual opportunity")
    distances = {t: error_ms(t, ref) for t in times}
    exact = [t for t, d in distances.items() if d == 0]
    return dict(
        exact=exact,
        near=[t for t, d in distances.items() if d <= SLACK],
        joint=[t for t in exact if cells[j, t]],
    )


def inputs(s: Sample, engine: SpeechStudy | None, variant: str) -> tuple[Lines, Clocks, Row]:
    audio = BASE / s.name / AUDIO
    if engine is None:
        original = recording(s.name)
        return (
            s.lines,
            s.clocks,
            dict(
                revision=original.provenance.revision,
                config=original.provenance.config_sha256,
                receipt=digest(BASE / s.name / "word-timings.json"),
                elapsed_ms=original.elapsed_ms,
                cpu_ms=original.cpu_ms,
                peak_kib=original.peak_rss_kib,
            ),
        )
    archive, lock = ARCHIVES[variant]
    check(PUBLIC / archive, lock)
    data = read(PUBLIC / archive)
    result, receipt = engine.turn(pcm(audio, s.length), "en")
    if (
        receipt != data["english"][s.name]["run"]
        or engine.fresh
        or result.error
        or not result.segments
    ):
        raise ValueError("changed or missing recorded speech")
    lines = tuple(
        Utterance(start_ms=round(r.start * 1000), end_ms=round(r.end * 1000), text=r.text.strip())
        for r in result.segments
    )
    clocks = tuple(
        tuple(Word.model_validate(w.model_dump()) for w in r.words) for r in result.segments
    )
    return (
        lines,
        clocks,
        dict(
            revision=data["revision"],
            config=engine.config,
            receipt=receipt["receipt_sha256"],
            elapsed_ms=result.elapsed_ms,
            cpu_ms=None,
            peak_kib=None,
        ),
    )


def timeline(index: Index, views: tuple[View, ...], lines: Lines, s: Sample) -> list[Row]:
    speech = fingerprint(index.binding, s.proxy)
    activity = Activity.create(views, index, lines, speech, s.length)
    activity.verify(index, lines, speech, s.length)
    output: list[Row] = []
    for op, other in zip(index.items, activity.positions, strict=True):
        w = op.window
        shown = w.times
        combined = sorted(set(bracket(w, shown)) | set(bracket(w, other)))
        if not set(combined) <= set(s.ticks):
            raise ValueError("unbound position")
        output.append(
            dict(
                word=op.event.word,
                at=op.event.at_ms,
                stop=op.event.end_ms,
                scope=op.scope,
                time=shown,
                activity=other,
                replay=combined,
            )
        )
    return output


def score(
    s: Sample, views: tuple[View, ...], cells: Cells, variant: str, engine: SpeechStudy | None
) -> Row:
    lines, clocks, metadata = inputs(s, engine, variant)
    index = build(lines, clocks, s.ticks, s.length, s.proxy)
    return measure(s, views, cells, index, lines, clocks, metadata, control=variant == BASELINE)


def measure(
    s: Sample,
    views: tuple[View, ...],
    cells: Cells,
    index: Index,
    lines: Lines,
    clocks: Clocks,
    metadata: Row,
    *,
    control: bool = False,
) -> Row:
    if lines[-1].end_ms > s.length:
        raise ValueError("outside recording")
    ops = index.items
    events = tuple(o.event for o in ops)
    pairs = pair(s, events, clocks)
    differences: list[int] = []
    if control:
        if ops != operations(s.name):
            raise ValueError("control index changed")
        by_id = assigned(s, events)
        differences = [
            r["ref"]
            for r in pairs
            if (None if r["match"] is None else events[int(r["match"])].word) != by_id.get(r["ref"])
        ]
    spans = timeline(index, views, lines, s)
    used: set[int] = set()
    for r in pairs:
        j = int(r["ref"])
        if r["match"] is not None:
            used.add(r["match"])
        if r["visible"]:
            for mode in MODES:
                times: tuple[int, ...] = (
                    () if r["match"] is None else tuple(spans[int(r["match"])][mode])
                )
                r[mode] = hits(j, s.refs[j], times, cells)
    rejected = [
        i for i, (line, ws) in enumerate(zip(lines, clocks, strict=True)) if not indexed(line, ws)
    ]
    return dict(
        metadata=metadata,
        index=index.binding,
        unbound_lines=rejected,
        unindexed=index.unindexed,
        words=sum(map(len, clocks)),
        lines=len(lines),
        control_differences=differences,
        positions=spans,
        cases=pairs,
        extras=[i for i in range(len(ops)) if i not in used],
    )


def metrics(all_runs: list[Row]) -> Row:
    rows = [r for result in all_runs for r in result["cases"]]
    visible = [r for r in rows if r["visible"]]
    total = sum(len(result["positions"]) for result in all_runs)
    matches = sum(r["match"] is not None for r in rows)
    return dict(
        speech=counts(matches, total, len(rows)),
        hidden=len(rows) - len(visible),
        hidden_matched=sum(r["match"] is not None and not r["visible"] for r in rows),
        misses=dict(Counter(r["miss"] for r in rows if r["miss"])),
        elapsed_ms=sum(result["metadata"]["elapsed_ms"] for result in all_runs),
        visual={
            mode: {
                m: [sum(bool(r[mode][m]) for r in visible), len(visible)]
                for m in ("joint", "near", "exact")
            }
            for mode in MODES
        },
    )


def compare(base: Row, candidate: Row) -> Row:
    a = metrics([base])
    b = metrics([candidate])
    changes: dict[str, list[int]] = {}
    if candidate["control_differences"] or base["control_differences"]:
        changes["unvalidated_matcher"] = base["control_differences"]
    for k in ("precision", "recall"):
        n, d = a["speech"][k]
        x, y = b["speech"][k]
        if x * d < n * y or not y:
            changes["lower_" + k] = [x, y]
    if b["elapsed_ms"] > 2 * a["elapsed_ms"]:
        changes["time_veto"] = [b["elapsed_ms"]]
    for mode in MODES:
        for metric in ("exact", "near"):
            if b["visual"][mode][metric][0] < a["visual"][mode][metric][0]:
                changes["lower_" + mode + "_" + metric] = b["visual"][mode][metric]
    for r, s in zip(base["cases"], candidate["cases"], strict=True):
        if r["ref"] != s["ref"] or r["visible"] != s["visible"]:
            raise ValueError("shifted reference")
        j = r["ref"]
        if r["match"] is not None and s["match"] is None:
            changes.setdefault("lost_speech", []).append(j)
        if r["visible"]:
            for mode in MODES:
                if r[mode]["joint"] and not s[mode]["joint"]:
                    changes.setdefault("lost_" + mode + "_joint", []).append(j)
    return changes


def eligible(control: Row, trial: Row, deltas: dict[str, Row]) -> bool:
    if any(v for v in deltas.values()):
        return False
    n, d = control["speech"]["f1"]
    x, y = trial["speech"]["f1"]
    return bool(
        x * d > n * y or trial["visual"]["time"]["joint"][0] > control["visual"]["time"]["joint"][0]
    )


def main() -> None:
    start, cpu = perf_counter(), process_time()
    check(PUBLIC / "anchor-transfer-protocol.md", PROTOCOL)
    engines = {k: SpeechStudy(offline=True, large=k == "large-v3") for k in ARCHIVES}
    records: Row = {}
    variants = (BASELINE, *engines)
    for name in DEV:
        s = sample(name)
        cells = grades(name)
        views = scan(BASE / name / VIDEO, s.proxy, s.length)
        arms: Row = {}
        for model in variants:
            row = score(s, views, cells, model, engines.get(model))
            stat = metrics([row])
            print(
                name,
                model,
                "P/R",
                stat["speech"]["precision"],
                stat["speech"]["recall"],
                "joint",
                [stat["visual"][k]["joint"][0] for k in MODES],
                stat["misses"],
                "diff",
                row["control_differences"],
                flush=True,
            )
            arms[model] = dict(**row, counts=stat)
        records[name] = dict(video=s.proxy, audio=fixed(name).audio, arms=arms)
    summary = {k: metrics([r["arms"][k] for r in records.values()]) for k in variants}
    verdicts: Row = {}
    for model, engine in engines.items():
        if engine.fresh or engine.cached != len(DEV):
            raise ValueError("replay incomplete")
        changes = {k: compare(r["arms"][BASELINE], r["arms"][model]) for k, r in records.items()}
        verdicts[model] = dict(
            changes=changes, eligible=eligible(summary[BASELINE], summary[model], changes)
        )
    if any(
        (m["speech"]["recall"][1], m["hidden"], m["visual"]["time"]["joint"][1]) != (41, 10, 31)
        for m in summary.values()
    ):
        raise ValueError("wrong reference population")
    print(
        "Named recordings",
        len(DEV),
        "new calls",
        sum(e.fresh for e in engines.values()),
        "eligible",
        [k for k, v in verdicts.items() if v["eligible"]],
    )
    write(
        RESULTS,
        dict(
            protocol=PROTOCOL,
            origin="provisional-ai",
            recordings=records,
            summary=summary,
            verdicts=verdicts,
        ),
    )
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(
        "Replay wall, worker CPU, child CPU s",
        round(perf_counter() - start, 3),
        round(process_time() - cpu, 3),
        round(child.ru_utime + child.ru_stime, 3),
        "peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        child.ru_maxrss,
    )


if __name__ == "__main__":
    main()
