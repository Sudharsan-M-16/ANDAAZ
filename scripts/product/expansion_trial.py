"""Local development trial. No generated strings or source text in shareable files."""

import asyncio
import math
import os
import resource
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter_ns, process_time_ns

import numpy as np

from andaaz.cache import fingerprint
from andaaz.inputs import digest
from andaaz.meaning import BATCH, CONFIG, Matrix
from andaaz.passages import pieces
from andaaz.session import lock_job, private_directory
from andaaz.strands_local import CONTEXT, MAX_TOKENS

from . import expansion, passages, pointer_trial
from .adapter import LARGE_MODEL, REVIEWED
from .events import Row, write
from .meaning_assets import encoder
from .meaning_inputs import Inputs
from .meaning_trial import batch
from .ordering import read
from .related_check import passage_rows
from .vision import PUBLIC, config, key_for, one, safe

PLAN = PUBLIC / "expansion-protocol.md"
LOCK = PUBLIC / "expansion-inputs.json"
RECORDS = PUBLIC / "expansion-turns.json"
REPORT = PUBLIC / "expansion-scores.json"
CACHE = passages.HOME.parent / "expansion"
type Groups = list[list[str]]
type Response = dict[str, tuple[str, ...]]


def enroll(lines: list[str]) -> tuple[Groups, dict[str, str]]:
    request: dict[str, str] = {}
    groups: Groups = []
    for line in lines:
        keys: list[str] = []
        for snippet in expansion.requests(line):
            key = key_for(LARGE_MODEL, "expansion", snippet, ())
            if request.setdefault(key, snippet) != snippet:
                raise ValueError("key used for different texts")
            keys.append(key)
        groups.append(keys)
    return groups, request


def prepare(
    data: Inputs, lines: list[str], *, freeze: bool
) -> tuple[list[Row], Groups, dict[str, str]]:
    rows = passage_rows(data)
    groups, requests = enroll(lines)
    if len(lines) != 45 or sum(map(len, groups)) != 91 or len(rows) != 196:
        raise ValueError("changed development sources")
    expected = dict(
        plan=digest(PLAN),
        baseline=digest(passages.OUTPUT),
        model=LARGE_MODEL,
        weights=REVIEWED[LARGE_MODEL],
        config=config("expansion"),
        encoder=CONFIG,
        runner=digest(Path(__file__)),
        policy=digest(Path(expansion.__file__)),
        control=digest(Path(pointer_trial.__file__)),
        ordered_groups=groups,
        scopes=[[r["key"], r["book"], r["scope"]] for r in rows],
    )
    if freeze:
        write(LOCK, expected)
    if LOCK.is_symlink() or read(LOCK) != expected:
        raise ValueError("changed enrollment")
    print(len(lines), "lines", len(requests), "distinct local inputs", digest(LOCK), flush=True)
    return rows, groups, requests


async def capture(requests: dict[str, str], *, live: bool) -> tuple[Response, Row]:
    phrases: Response = {}
    records: Row = {}
    fresh = 0
    for key, text in requests.items():
        receipt, cached = await one(LARGE_MODEL, "expansion", text, (), online=live)
        if receipt.key != key:
            raise ValueError("wrong source attribution")
        fresh += int(not cached)
        forms: tuple[str, ...] = ()
        status: str = receipt.status
        if status == "ok":
            if (
                not receipt.turn.input_tokens
                or receipt.turn.input_tokens + MAX_TOKENS >= CONTEXT
                or not receipt.raw
            ):
                status = "invalid"
            else:
                forms = expansion.parse(receipt.raw)
        records[key] = dict(
            status=status, trace=safe(receipt), phrases=len(forms), digest=fingerprint(forms)
        )
        phrases[key] = forms
        if status != "ok" or len(records) % 10 == 0 or len(records) == len(requests):
            print("processed", len(records), "fresh", fresh, "latest", status, flush=True)
    return phrases, records


def embed(groups: Groups, forms: Response, *, live: bool) -> tuple[list[Matrix | None], Row]:
    per_line = [list(dict.fromkeys(p for k in keys for p in forms[k])) for keys in groups]
    texts = list(dict.fromkeys(p for group in per_line for p in group))
    if not texts:
        raise ValueError("no inputs for calibration")
    mapping: dict[str, Matrix] = {}
    elapsed = fresh = 0
    model = encoder() if live else None
    with private_directory(CACHE, create=live), lock_job(CACHE):
        for offset in range(0, len(texts), BATCH):
            part = texts[offset : offset + BATCH]
            vectors, us, new = batch(CACHE, "query", part, model)
            elapsed += us
            fresh += int(new)
            for index, p in enumerate(part):
                mapping[p] = vectors[index : index + 1]
    print(len(mapping), "distinct phrases", fresh, "new batches", elapsed, "original encoding us")
    return [np.vstack([mapping[p] for p in group]) if group else None for group in per_line], dict(
        us=elapsed,
        batches=math.ceil(len(texts) / BATCH),
        distinct=len(texts),
        digest=fingerprint([fingerprint(m.tobytes().hex()) for m in mapping.values()]),
        per_line=list(map(len, per_line)),
    )


def score(
    data: Inputs,
    lines: list[str],
    rows: list[Row],
    extra: list[Matrix | None],
    groups: Groups,
    records: Row,
    *,
    live: bool,
) -> None:
    books = [i for i, c in enumerate(data.shelf.chapters) for _ in c.quotes]
    _, vectors, _, times = passages.previous(data, lines)
    original, _ = passages.build([pieces(t) for t in lines], None)
    failed = {
        i for i, group in enumerate(groups) if any(records[k]["status"] != "ok" for k in group)
    }
    index = expansion.Index(original, extra)
    threshold, count = index.calibrate(books)
    delays: list[int] = []
    for q in data.queries:
        items = [r for r in rows if r["key"] == q.key]
        query = vectors["query", q.text]
        start = perf_counter_ns()
        for r in items:
            ids = [i for i, b in enumerate(books) if r["scope"] == "archive" or b == r["book"]]
            r["failed"] = not failed.isdisjoint(ids)
            found = index.rank(query, ids, r["concept"], r["short"], threshold)
            if any(
                not set(out) <= set(ids) or out[: len(r["concept"])] != r["concept"]
                for out in found.values()
            ):
                raise ValueError("wrong scope or prefix")
            r.update(found)
        delays.append(times[q.text] + (perf_counter_ns() - start) // 1000)
    stats = {k: pointer_trial.metrics(rows, k) for k in ("short", *expansion.MODES)}
    misses = sum(t["status"] != "ok" for t in records.values())
    if live:
        p95 = pointer_trial.p95(delays)
    else:
        if REPORT.is_symlink():
            raise ValueError("unsafe score file")
        prior = read(REPORT)
        delays = prior["query_us"]
        if len(delays) != len(data.queries) or any(type(v) is not int or v < 0 for v in delays):
            raise ValueError("missing original timings")
        p95 = pointer_trial.p95(delays)
    print(
        "background probes",
        count,
        "threshold",
        threshold,
        "failed turns",
        misses,
        "warm p95 us",
        p95,
    )
    for method, item in stats.items():
        item["eligible"] = (
            None
            if method == "short"
            else pointer_trial.qualifies(
                item, stats["short"], ms=math.ceil(p95 / 1000), failures=misses
            )
        )
        item["raw_empty"] = sum(r["group"] == "absent" and not r[method] for r in rows)
        a = item["archive_related"]
        print(
            method,
            "archive",
            a["hits"],
            "first",
            a["first"],
            "single",
            item["single_related"]["hits"],
            "absent declined",
            item["absent_declined"],
            "empty",
            item["raw_empty"],
            "eligible",
            item["eligible"],
        )
    write(
        REPORT,
        dict(
            inputs=digest(LOCK),
            responses=digest(RECORDS),
            threshold=threshold,
            count=count,
            query_us=delays,
            stats=stats,
            rows=rows,
        ),
    )


def main(mode: str) -> None:
    if mode not in ("freeze", "check", "run", "replay"):
        raise ValueError("unknown expansion task")
    start, cpu = perf_counter_ns(), process_time_ns()
    data = passages.inputs()
    lines = [q.line.text for c in data.shelf.chapters for q in c.quotes]
    rows, groups, requests = prepare(data, lines, freeze=mode == "freeze")
    if mode in ("check", "freeze"):
        return
    live = mode == "run"
    if live and (REPORT.exists() or REPORT.is_symlink()):
        raise ValueError("completed trial, use replay")
    forms, traces = asyncio.run(capture(requests, live=live))
    index_start = perf_counter_ns()
    extra, info = embed(groups, forms, live=live)
    totals: Row = dict(
        status=dict(Counter(r["status"] for r in traces.values())),
        tokens_in=sum(r["trace"]["turn"]["input_tokens"] or 0 for r in traces.values()),
        tokens_out=sum(r["trace"]["turn"]["output_tokens"] or 0 for r in traces.values()),
        model_ms=sum(r["trace"]["turn"]["elapsed_ms"] for r in traces.values()),
    )
    print(totals, "vector setup wall ms", (perf_counter_ns() - index_start) // 1_000_000)
    write(RECORDS, dict(inputs=digest(LOCK), records=traces, totals=totals, encoder=info))
    score(data, lines, rows, extra, groups, traces, live=live)
    print(
        "wall ms",
        (perf_counter_ns() - start) // 1_000_000,
        "client cpu ms",
        (process_time_ns() - cpu) // 1_000_000,
        "peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1])
