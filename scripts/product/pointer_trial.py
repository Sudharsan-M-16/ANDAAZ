"""Replay short-passage controls, then evaluate a closed local source-pointer trial."""

import asyncio
import json
import math
import os
import resource
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter, process_time

from andaaz.inputs import digest
from andaaz.strands_local import CONTEXT, MAX_TOKENS

from . import passages, pointers
from .adapter import LARGE_MODEL, REVIEWED
from .events import Row, write
from .navigation import check
from .ordering import read
from .related_check import passage_rows
from .vision import PUBLIC, config, key_for, one, safe

PLAN = "64d05f282f89f3d7ce207ae6c003d2b66b5a092fcfb7d0e30faafe927a58000a"
LOCK = PUBLIC / "pointers-inputs.json"
RESULT = PUBLIC / "pointers-turns.json"
SCORE = PUBLIC / "pointers-scores.json"
type Inputs = dict[str, str]


def prepare(*, freeze: bool = False) -> tuple[list[Row], Inputs]:
    check(PUBLIC / "pointers-protocol.md", PLAN)
    data = passages.inputs()
    rows = passage_rows(data)
    texts = [q.line.text for c in data.shelf.chapters for q in c.quotes]
    books = [i for i, c in enumerate(data.shelf.chapters) for _ in c.quotes]
    queries = {q.key: q.text for q in data.queries}
    us = read(passages.OUTPUT)["run"]["queries_us"]
    times = {q.key: u for q, u in zip(data.queries, us, strict=True)}
    inputs: Inputs = {}
    cases: list[Row] = []
    for r in rows:
        scope = [i for i, b in enumerate(books) if r["scope"] == "archive" or b == r["book"]]
        if not set(r["short"] + r["labels"]) <= set(scope):
            raise ValueError("displaced scope")
        key = None
        if not r["concept"]:
            text = pointers.request([texts[i] for i in scope], queries[r["key"]])
            key = key_for(LARGE_MODEL, "pointers", text, ())
            if inputs.setdefault(key, text) != text:
                raise ValueError("reused request key")
        r.update(scope_ids=scope, prompt=key, ranking_us=times[r["key"]])
        cases.append(dict(query=r["key"], scope=r["scope"], prompt=key))
    if len(rows) != 196 or sum(r["prompt"] is not None for r in rows) != 129:
        raise ValueError("changed study population")
    expected = dict(
        plan=PLAN,
        baseline=digest(passages.OUTPUT),
        model=LARGE_MODEL,
        weights=REVIEWED[LARGE_MODEL],
        config=config("pointers"),
        policy=digest(Path(pointers.__file__)),
        runner=digest(Path(__file__)),
        cases=cases,
    )
    if freeze:
        write(LOCK, expected)
    if LOCK.is_symlink() or read(LOCK) != expected:
        raise ValueError("enrollment changed")
    print(
        "196 rankings, 67 preserved,",
        len(inputs),
        "distinct new requests",
        digest(LOCK),
        flush=True,
    )
    return rows, inputs


async def capture(inputs: Inputs, *, live: bool) -> Row:
    start, cpu = perf_counter(), process_time()
    records: Row = {}
    fresh = 0
    for key, prompt in inputs.items():
        receipt, cached = await one(LARGE_MODEL, "pointers", prompt, (), online=live)
        if key != receipt.key:
            raise ValueError("wrong response")
        fresh += int(not cached)
        positions = None
        status: str = receipt.status
        if status == "ok" and receipt.raw is not None:
            try:
                count = len(json.loads(prompt)["sources"])
                if (
                    not receipt.turn.input_tokens
                    or receipt.turn.input_tokens + MAX_TOKENS >= CONTEXT
                ):
                    raise ValueError("insufficient context")
                positions = pointers.parse(receipt.raw, count)
            except ValueError:
                status = "invalid"
        records[key] = dict(positions=positions, status=status, trace=safe(receipt))
        if len(records) % 10 == 0 or status != "ok" or len(records) == len(inputs):
            print("processed", len(records), "fresh", fresh, "latest", status, flush=True)
    print(
        "wall s",
        round(perf_counter() - start, 3),
        "client CPU s",
        round(process_time() - cpu, 3),
        "client peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    write(RESULT, dict(enrollment=digest(LOCK), records=records))
    return records


def summarize(rows: list[Row], mode: str) -> Row:
    lost: dict[str, list[int]] = {}
    gained: dict[str, list[int]] = {}
    hits = first = empty = 0
    for r in rows:
        truth = set(r["labels"])
        prior = truth.intersection(r["short"])
        current = truth.intersection(r[mode])
        hits += len(current)
        first += int(bool(r[mode]) and r[mode][0] in truth)
        empty += int(not r[mode] and not r["failed"])
        if prior - current:
            lost[r["key"]] = sorted(prior - current)
        if current - prior:
            gained[r["key"]] = sorted(current - prior)
    return dict(
        queries=len(rows),
        targets=sum(len(r["labels"]) for r in rows),
        hits=hits,
        first=first,
        empty=empty,
        lost=lost,
        gained=gained,
    )


def metrics(rows: list[Row], mode: str) -> Row:
    report: Row = {}
    for scope in ("archive", "single"):
        for group in ("related", "legacy"):
            report[scope + "_" + group] = summarize(
                [r for r in rows if r["group"] == group and r["scope"] == scope], mode
            )
    archive = [r for r in rows if r["scope"] == "archive" and r["group"] == "related"]
    for kind in ("book", "language"):
        report[kind] = {
            str(value): summarize([r for r in archive if r[kind] == value], mode)["hits"]
            for value in sorted({r[kind] for r in archive})
        }
    report["absent_declined"] = sum(
        r["group"] == "absent" and not r[mode] and not r["failed"] for r in rows
    )
    report["delta_pp"] = passages.bootstrap(archive, mode)
    return report


def qualifies(g: Row, base: Row, *, ms: int, failures: int) -> bool:
    return (
        failures == 0
        and ms <= 500
        and g["absent_declined"] == 12
        and all(
            not g[key]["lost"]
            for key in ("archive_related", "archive_legacy", "single_related", "single_legacy")
        )
        and g["archive_related"]["hits"] >= base["archive_related"]["hits"] + 4
        and g["archive_related"]["first"] >= base["archive_related"]["first"]
        and all(sum(n > base[k][key] for key, n in g[k].items()) >= 2 for k in ("book", "language"))
    )


def p95(values: list[int]) -> int:
    return sorted(values)[math.ceil(len(values) * 0.95) - 1]


def score(rows: list[Row], records: Row) -> None:
    latency: list[int] = []
    for r in rows:
        key = r["prompt"]
        r["failed"] = False
        if key is None:
            if not r["concept"]:
                raise ValueError("missing request")
            r.update({mode: r["short"] for mode in pointers.MODES})
            continue
        turn = records[key]
        latency.append(turn["trace"]["turn"]["elapsed_ms"] + math.ceil(r["ranking_us"] / 1000))
        scope: list[int] = r["scope_ids"]
        prior = [scope.index(i) for i in r["short"]]
        r["failed"] = turn["status"] != "ok"
        if r["failed"] != (turn["positions"] is None):
            raise ValueError("invalid refusal")
        for mode in pointers.MODES:
            local = pointers.decide(mode, prior, turn["positions"], len(scope))
            r[mode] = [scope[k] for k in local]
    calls = [v["trace"]["turn"] for v in records.values()]
    failed = sum(int(r["failed"]) for r in rows)
    report = {mode: metrics(rows, mode) for mode in ("short", *pointers.MODES)}
    times = [t["elapsed_ms"] for t in calls]
    run: Row = dict(
        calls=len(calls),
        failures=failed,
        status=dict(Counter(v["status"] for v in records.values())),
        input_tokens=sum(t["input_tokens"] or 0 for t in calls),
        output_tokens=sum(t["output_tokens"] or 0 for t in calls),
        p95_ms=p95(times),
        warm_p95_ms=p95(times[1:]),
        combined_estimate_ms=p95(latency),
    )
    print(run)
    for mode, item in report.items():
        item["eligible"] = (
            qualifies(
                item,
                report["short"],
                ms=max(run["p95_ms"], run["combined_estimate_ms"]),
                failures=failed,
            )
            if mode != "short"
            else None
        )
        a = item["archive_related"]
        print(
            mode,
            "archive",
            a["hits"],
            "first",
            a["first"],
            "single",
            item["single_related"]["hits"],
            "lost",
            len(a["lost"]),
            "declined",
            item["absent_declined"],
            "eligible",
            item["eligible"],
        )
    write(SCORE, dict(lock=digest(LOCK), turns=digest(RESULT), run=run, report=report, rows=rows))


def main(action: str) -> None:
    if action not in ("freeze", "check", "run", "replay", "score"):
        raise ValueError("unknown pointer study phase")
    rows, requests = prepare(freeze=action == "freeze")
    if action in ("run", "replay", "score"):
        records = asyncio.run(capture(requests, live=action == "run"))
        if action == "score":
            score(rows, records)


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1] if len(sys.argv) == 2 else "")
