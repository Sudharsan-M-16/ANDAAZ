"""Offline development encoder run and cache-only scoring replay."""

import json
import math
import os
import resource
import sys
from collections.abc import Iterable
from pathlib import Path
from time import perf_counter_ns, process_time_ns

import numpy as np
from scripts.rc2.media import once

from andaaz.cache import fingerprint
from andaaz.inputs import digest
from andaaz.meaning import BATCH, CONFIG, DIM, Encoder, Matrix, Role, check_vectors, rank
from andaaz.session import checked_bytes, checked_file, lock_job, private_directory, save_new

from .meaning_assets import encoder
from .meaning_inputs import DECODERS, DOCS, LANGS, LOCK, Inputs, Row, locked
from .meaning_score import Vectors, compare, control, cooking, parallel

CACHE = Path("artifacts/ultimate/meaning")
RESULT = DOCS / "meaning-results.json"


def serialized(data: object) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def batch(
    home: Path, role: Role, texts: list[str], model: Encoder | None, index: Matrix | None = None
) -> tuple[Matrix, int, bool]:
    key = fingerprint(
        CONFIG, role, texts, None if index is None else fingerprint(index.tobytes().hex())
    )
    path = home / f"{key}.json"
    slot = home / ("reserved-" + key)
    fresh = False
    if not path.exists():
        if not model or slot.exists():
            raise ValueError("missing or interrupted embedding pass")
        save_new(home, slot.name, key.encode())
        start = perf_counter_ns()
        result = model.encode(texts, role)
        if index is not None:
            rank(index, result)
        us = (perf_counter_ns() - start) // 1000
        data = result.astype("<f4").tobytes().hex()
        save_new(home, path.name, serialized(dict(v=data, us=us, sha=fingerprint(key, data, us))))
        fresh = True
    if checked_bytes(slot, 64) != key.encode():
        raise ValueError("different reservation")
    record = json.loads(checked_file(path, 50000))
    data, us = record["v"], record["us"]
    if (
        set(record) != {"v", "us", "sha"}
        or type(us) is not int
        or us < 0
        or len(data) != len(texts) * DIM * 8
        or record["sha"] != fingerprint(key, data, us)
    ):
        raise ValueError("corrupt embedding entry")
    vectors: Matrix = np.frombuffer(bytes.fromhex(data), dtype="<f4").reshape(len(texts), DIM)
    check_vectors(vectors)
    return vectors, us, fresh


def encode(data: Inputs, model: Encoder | None) -> tuple[Vectors, Row, int]:
    cached: Vectors = {}
    calls = 0
    info: Row = {}

    def measure(name: str, role: Role, items: Iterable[str], index: Matrix | None = None) -> None:
        nonlocal calls
        ordered = list(items)
        pending = list(dict.fromkeys(t for t in ordered if t.strip() and (role, t) not in cached))
        times: list[int] = []
        count = 1 if index is not None else BATCH
        for start in range(0, len(pending), count):
            texts = pending[start : start + count]
            v, us, fresh = batch(CACHE, role, texts, model, index)
            for i, t in enumerate(texts):
                cached[(role, t)] = v[i : i + 1]
            calls += int(fresh)
            times.append(us)
        info[name] = dict(
            inputs=len(ordered),
            unique=len(pending),
            calls=len(times),
            us=times,
            total_us=sum(times),
        )
        if index is not None:
            info[name]["p95_us"] = sorted(times)[math.ceil(0.95 * len(times)) - 1]
        print(
            name,
            len(pending),
            "distinct for",
            len(ordered),
            "rows ·",
            len(times),
            "batches · recorded",
            sum(times),
            "µs",
            flush=True,
        )

    lines = [q.line.text for ch in data.shelf.chapters for q in ch.quotes]
    measure("lines", "passage", lines)
    index = np.vstack([cached["passage", text] for text in lines])
    measure("cooking", "query", (p.text for p in data.queries), index)
    measure("clean", "query", (s for lang in LANGS for s in data.clean[lang].values()))
    measure(
        "recognized",
        "query",
        (s for lang in LANGS for d in DECODERS for s in data.recognized[lang][d].values()),
    )
    return cached, info, calls


def trial(run: bool) -> None:
    t0, cpu = perf_counter_ns(), process_time_ns()
    data = locked()
    prior = control(data)
    start = perf_counter_ns()
    model = encoder() if run else None
    init = (perf_counter_ns() - start) // 1000
    with private_directory(CACHE, create=run), lock_job(CACHE):
        vectors, times, calls = encode(data, model)
    matched = parallel(data, vectors)
    cases = cooking(data, vectors, prior)
    counts = compare(cases, times["cooking"]["p95_us"])
    result: Row = dict(
        lock=digest(LOCK),
        config=CONFIG,
        paired=matched,
        kitchen=cases,
        performance=times,
        summary=counts,
        embedding=fingerprint(
            [(fingerprint(k), fingerprint(v.tobytes().hex())) for k, v in vectors.items()]
        ),
    )
    resource_use = dict(
        init_us=init,
        elapsed_us=(perf_counter_ns() - t0) // 1000,
        cpu_us=(process_time_ns() - cpu) // 1000,
        peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    print("New batches", calls, "· p95 µs", times["cooking"]["p95_us"], resource_use)
    if run:
        if calls != sum(d["calls"] for d in times.values()):
            raise ValueError("initial timing requires a full fresh run")
        once(RESULT, serialized(result | {"run": resource_use}).decode() + "\n")
    else:
        saved = json.loads(checked_file(RESULT, 2_000_000))
        if result != {k: v for k, v in saved.items() if k != "run"}:
            raise ValueError("replay differs")
    for scope in ("single", "archive"):
        for key in ("legacy", "related"):
            r = counts[scope][key]
            print(
                scope,
                key,
                [r[m]["recovered"] for m in ("concept", "dense", "fill")],
                "/",
                r["targets"],
                "lost",
                r["fill"]["lost"],
            )
    print(
        "Absent",
        counts["absent"]["fill"]["returned"],
        "/12 · exploratory",
        counts["opt_in"],
        "automatic",
        counts["automatic"],
    )
    for method in ("clean", "paired", *DECODERS):
        items = [r for pair, r in matched.items() if pair.endswith("-" + method)]
        print(
            method,
            "top 5",
            *[sum(r[m]["top5"] for r in items) for m in ("literal", "dense")],
            "/",
            sum(r["dense"]["n"] for r in items),
        )
    print("Evidence", digest(RESULT))


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] not in (["run"], ["replay"]):
        raise ValueError("choose run or replay")
    trial(sys.argv[1] == "run")
