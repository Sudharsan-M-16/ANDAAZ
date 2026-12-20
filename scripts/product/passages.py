"""Compare fixed retrieval policies using prior speech and query vectors, new text spans only."""

import json
import math
import os
import random
import resource
import sys
from pathlib import Path
from time import perf_counter_ns, process_time_ns

import numpy as np
from scripts.library import development
from scripts.rc2.media import DEV, once

from andaaz.cache import fingerprint
from andaaz.inputs import digest
from andaaz.library import Shelf
from andaaz.meaning import BATCH, CONFIG, Encoder, Matrix, ordered
from andaaz.passages import METHODS, PassageIndex, pieces
from andaaz.session import checked_file, lock_job, private_directory

from .meaning_assets import encoder
from .meaning_inputs import DOCS, LOCK, Inputs, Row, prompts
from .meaning_score import Vectors, control, cooking
from .meaning_trial import CACHE, RESULT, batch, serialized

HOME = CACHE.parent / "passages"
PLAN = DOCS / "passages-protocol.md"
FROZEN = DOCS / "passages-freeze.json"
OUTPUT = DOCS / "passages-results.json"


def inputs() -> Inputs:
    if [digest(p) for p in [PLAN, RESULT, LOCK]] != [
        "b90ba6a5c29dfb6fc1260456348b22bb05c70e015dd7d197df874e81577bb421",
        "fe4dd6fa2482d04d622661bd9958f3ffe18ed8b3d7343599440cb2637d23d609",
        "3e12f48dba32e69f3bd13fc468ed576e5ad82528127526580396350e3953f389",
    ]:
        raise ValueError("changed study")
    frozen = json.loads(checked_file(LOCK))
    if frozen["config"] != CONFIG or any(
        digest(Path(p)) != sha for p, sha in frozen["files"].items()
    ):
        raise ValueError("source or control changed")
    shelf = Shelf(chapters=tuple(b.chapter for b in development()))
    if [c.speech for c in shelf.chapters] != frozen["speech"]:
        raise ValueError("wrong development transcript")
    return Inputs({}, {}, shelf, prompts(shelf))


def previous(data: Inputs, lines: list[str]) -> tuple[Matrix, Vectors, list[Row], dict[str, int]]:
    vectors: Vectors = {}
    times: dict[str, int] = {}
    unique = list(dict.fromkeys(lines))
    for i in range(0, len(unique), BATCH):
        part = unique[i : i + BATCH]
        group, _, _ = batch(CACHE, "passage", part, None)
        for j, t in enumerate(part):
            vectors["passage", t] = group[j : j + 1]
    whole = np.vstack([vectors["passage", t] for t in lines])
    for q in data.queries:
        if q.text not in times:
            v, us, _ = batch(CACHE, "query", [q.text], None, whole)
            vectors["query", q.text] = v
            times[q.text] = us
    rows = cooking(data, vectors, control(data))
    if len(rows) != 196 or rows != json.loads(checked_file(RESULT, 2_000_000))["kitchen"]:
        raise ValueError("earlier rankings differ")
    print("Confirmed all 196 original rankings on 45 rows using cache only.", flush=True)
    return whole, vectors, rows, times


def build(spans: list[tuple[str, ...]], model: Encoder | None) -> tuple[list[Matrix], Row]:
    groups: dict[str, Matrix] = {}
    phrases = list(dict.fromkeys(p for s in spans for p in s))
    us = calls = 0
    for i in range(0, len(phrases), BATCH):
        texts = phrases[i : i + BATCH]
        group, duration, fresh = batch(HOME, "query", texts, model)
        us += duration
        calls += int(fresh)
        for j, t in enumerate(texts):
            groups[t] = group[j : j + 1]
    print("New batches", calls, "· distinct phrases", len(phrases), "· encode µs", us, flush=True)
    return [np.vstack([groups[t] for t in s]) for s in spans], dict(
        distinct=len(phrases),
        batches=math.ceil(len(phrases) / BATCH),
        us=us,
        digest=fingerprint([fingerprint(v.tobytes().hex()) for v in groups.values()]),
    )


def outcomes(rows: list[Row], method: str) -> Row:
    def hits(r: Row, k: str) -> set[int]:
        return set(r["labels"]) & set(r[k])

    return dict(
        n=len(rows),
        expected=sum(len(r["labels"]) for r in rows),
        hits=sum(len(hits(r, method)) for r in rows),
        first=sum(r[method][0] in r["labels"] for r in rows),
        absent_returns=sum(not r["labels"] and bool(r[method]) for r in rows),
        lost=[r["key"] for r in rows if hits(r, "fill") - hits(r, method)],
        gained=[r["key"] for r in rows if hits(r, method) - hits(r, "fill")],
        missing=[r["key"] for r in rows if set(r["labels"]) - hits(r, method)],
    )


def bootstrap(rows: list[Row], method: str) -> list[float]:
    rng = random.Random(904)
    offsets = [
        sum(
            int(r["labels"][0] in r[method]) - int(r["labels"][0] in r["fill"])
            for r in rows
            if r["intent"] == key
        )
        for key in sorted({r["intent"] for r in rows})
    ]
    if len(offsets) != 15 or len(rows) != 60:
        raise ValueError("unexpected comparison population")
    delta = sorted(sum(rng.choices(offsets, k=15)) * 100 / len(rows) for _ in range(10_000))
    return [round(delta[i], 4) for i in (249, 9749)]


def compare(rows: list[Row]) -> Row:
    report: Row = {}
    corpus = [r for r in rows if r["group"] == "related" and r["scope"] == "archive"]
    for method in ("fill", *METHODS):
        group: Row = {}
        for scope in ("single", "archive"):
            for name in ("legacy", "related"):
                group[scope + "_" + name] = outcomes(
                    [r for r in rows if r["scope"] == scope and r["group"] == name], method
                )
        for key in ("language", "book"):
            group[key] = {
                str(v): outcomes([r for r in corpus if r[key] == v], method)["hits"]
                for v in sorted({r[key] for r in corpus})
            }
        group["absent"] = outcomes([r for r in rows if not r["labels"]], method)["absent_returns"]
        group["delta_pp"] = bootstrap(corpus, method)
        report[method] = group
    return report


def decide(report: Row, p95_us: int) -> str | None:
    reference = report["fill"]
    eligible: list[str] = []
    for method in METHODS:
        group = report[method]
        if (
            group["archive_related"]["hits"] >= reference["archive_related"]["hits"] + 4
            and all(
                group[k]["hits"] >= reference[k]["hits"]
                for k in ("single_related", "single_legacy", "archive_legacy")
            )
            and all(
                sum(v > reference[k][j] for j, v in group[k].items()) >= 2
                for k in ("language", "book")
            )
            and p95_us < 500000
        ):
            eligible.append(method)
    return max(
        eligible,
        key=lambda m: (report[m]["archive_related"]["hits"], report[m]["archive_related"]["first"]),
        default=None,
    )


def trial(mode: str) -> None:
    t0, cpu = perf_counter_ns(), process_time_ns()
    data = inputs()
    texts = [q.line.text for chapter in data.shelf.chapters for q in chapter.quotes]
    books = [i for i, ch in enumerate(data.shelf.chapters) for _ in ch.quotes]
    spans = [pieces(t) for t in texts]
    old, queries, rows, times = previous(data, texts)
    paths = [Path(__file__), Path("src/andaaz/passages.py"), PLAN, RESULT, LOCK]
    lock = dict(inputs={p.name: digest(p) for p in paths}, split=fingerprint(spans), config=CONFIG)
    if mode == "freeze":
        once(FROZEN, json.dumps(lock, indent=2, sort_keys=True) + "\n")
        print("Registered", sum(map(len, spans)), "spans", digest(FROZEN))
        return
    if mode not in ("run", "replay") or lock != json.loads(checked_file(FROZEN)):
        raise ValueError("unregistered search")
    if mode == "run" and OUTPUT.exists():
        raise ValueError("completed trial, use replay")
    started = perf_counter_ns()
    model = encoder() if mode == "run" else None
    init_us = (perf_counter_ns() - started) // 1000
    started = perf_counter_ns()
    with private_directory(HOME, create=model is not None), lock_job(HOME):
        groups, info = build(spans, model)
    scopes: dict[int, tuple[list[int], PassageIndex]] = {}
    for scope in [-1, *range(len(DEV))]:
        indices = [i for i, book in enumerate(books) if scope == -1 or book == scope]
        scopes[scope] = indices, PassageIndex(old[indices], [groups[i] for i in indices])
    index_us = (perf_counter_ns() - started) // 1000
    durations: list[int] = []
    for q in data.queries:
        vector = queries["query", q.text]
        group = [r for r in rows if r["key"] == q.key]
        started = perf_counter_ns()
        for row in group:
            ids, engine = scopes[q.book if row["scope"] == "single" else -1]
            for method, hits in engine.search(vector).items():
                prefix = row["concept"]
                answer = ordered(prefix, [ids[i] for i in hits], len(texts))
                if answer[: len(prefix)] != prefix or not set(answer) <= set(ids):
                    raise ValueError("displaced concept or source")
                row[method] = answer
        durations.append(times[q.text] + (perf_counter_ns() - started) // 1000)
    p95 = sorted(durations)[math.ceil(0.95 * len(durations)) - 1]
    report = compare(rows)
    output: Row = dict(freeze=digest(FROZEN), index=info, cases=rows, report=report)
    if mode == "run":
        stats = dict(
            load_us=init_us,
            index_us=index_us,
            query_p95_us=p95,
            queries_us=durations,
            wall_us=(perf_counter_ns() - t0) // 1000,
            cpu_us=(process_time_ns() - cpu) // 1000,
            peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        )
        once(
            OUTPUT,
            serialized(output | {"run": stats, "eligible": decide(report, p95)}).decode() + "\n",
        )
    saved = json.loads(checked_file(OUTPUT))
    if output != {k: v for k, v in saved.items() if k not in ("run", "eligible")} or saved[
        "eligible"
    ] != decide(report, saved["run"]["query_p95_us"]):
        raise ValueError("rankings or decision changed")
    for policy, summary in report.items():
        print(
            policy,
            "archive, local, archive legacy, local legacy, absent",
            *(
                summary[k]["hits"]
                for k in ("archive_related", "single_related", "archive_legacy", "single_legacy")
            ),
            summary["absent"],
            "language",
            summary["language"],
            "delta pp",
            summary["delta_pp"],
        )
    print(
        "Eligible for navigation",
        saved["eligible"],
        {k: v for k, v in saved["run"].items() if k != "queries_us"},
    )


if __name__ == "__main__":
    os.umask(0o077)
    trial(sys.argv[1])
