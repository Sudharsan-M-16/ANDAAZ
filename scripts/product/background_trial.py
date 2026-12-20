"""Reproduce frozen navigation and compare background adjustment on cached vectors."""

import math
import sys
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from andaaz.cache import fingerprint
from andaaz.inputs import digest
from andaaz.meaning import Matrix
from andaaz.passages import pieces

from . import background, meaning_trial, passages, pointer_trial, related_check
from .background import ARMS, LANGS, Background, partition
from .events import write
from .meaning_inputs import DOCS, LOCK, Inputs, Row, locked
from .meaning_score import Vectors
from .ordering import read

PLAN = DOCS / "background-protocol.md"
INDEX = DOCS / "background-inputs.json"
SCORES = DOCS / "background-scores.json"


def examples(data: Inputs, table: Vectors, ids: list[str]) -> dict[str, Matrix]:
    return {k: np.vstack([table["query", data.clean[k][i]] for i in ids]) for k in LANGS}


def setup(
    data: Inputs, freeze: bool
) -> tuple[list[Row], Vectors, dict[int, tuple[Background, list[int]]], dict[str, int]]:
    rows = related_check.passage_rows(data)
    lines = [q.line.text for ch in data.shelf.chapters for q in ch.quotes]
    books = [i for i, ch in enumerate(data.shelf.chapters) for _ in ch.quotes]
    spans = [pieces(t) for t in lines]
    groups, info = passages.build(spans, None)
    table, timing, calls = meaning_trial.encode(data, None)
    if calls or len(data.queries) != 104 or len(rows) != 196 or len(groups) != 45:
        raise ValueError("wrong study population or uncached data")
    fit, cal = partition(data.clean, [s for g in spans for s in g] + [q.text for q in data.queries])
    if len(data.clean["ta"].keys() & data.clean["hi"].keys() & data.clean["en"].keys()) != 126:
        raise ValueError("wrong reference partition")
    if sum(map(len, (fit, cal))) < 100:
        raise ValueError("insufficient calibration examples")
    unique = dict.fromkeys(q.text for q in data.queries)
    times: dict[str, int] = dict(zip(unique, timing["cooking"]["us"], strict=True))
    # The archive and each recording need separate line statistics and thresholds.
    indexes: dict[int, tuple[Background, list[int]]] = {}
    for scope in (-1, 0, 1, 2):
        loc = [i for i, b in enumerate(books) if scope in (-1, b)]
        index = Background(
            [lines[i] for i in loc],
            [groups[i] for i in loc],
            examples(data, table, fit),
            examples(data, table, cal),
        )
        indexes[scope] = index, loc
    frozen = dict(
        protocol=digest(PLAN),
        inputs=digest(LOCK),
        baseline=digest(passages.OUTPUT),
        policy=digest(Path(background.__file__)),
        driver=digest(Path(__file__)),
        metrics=digest(Path(pointer_trial.__file__)),
        replay=digest(Path(related_check.__file__)),
        representations=fingerprint([v.astype("<f4").tobytes().hex() for v in table.values()]),
        views=info["digest"],
        timings=fingerprint(list(times.values())),
        fit=fit,
        calibration=cal,
        cutoffs={str(k): v[0].cutoffs for k, v in indexes.items()},
        cases=fingerprint(rows),
    )
    if freeze:
        write(INDEX, frozen)
    if INDEX.is_symlink() or read(INDEX) != frozen:
        raise ValueError("changed experiment inputs")
    print("shared IDs 126 · fit", len(fit), "· calibration", len(cal), "· new model calls", calls)
    return rows, table, indexes, times


def trial(action: str) -> None:
    if action not in ("freeze", "score", "replay"):
        raise ValueError("unknown step")
    data = locked()
    rows, table, indexes, times = setup(data, action == "freeze")
    if action == "freeze":
        return
    delays: list[int] = []
    for q in data.queries:
        cases = [r for r in rows if r["key"] == q.key]
        tick = perf_counter_ns()
        for r in cases:
            index, loc = indexes[-1 if r["scope"] == "archive" else r["book"]]
            retained = [loc.index(i) for i in r["short"]] if r["concept"] else []
            orders = index.search(q.text, table["query", q.text], retained)
            for name, rank in orders.items():
                r[name] = [loc[j] for j in rank]
                if (
                    len(rank) > 5
                    or len(rank) != len(set(rank))
                    or r[name][: len(r["concept"])] != r["concept"]
                ):
                    raise ValueError("invalid ranking or changed term match")
            r["failed"] = False
        delays.append(times[q.text] + (perf_counter_ns() - tick) // 1000)
    if action == "replay":
        if SCORES.is_symlink():
            raise ValueError("linked results")
        delays = read(SCORES)["estimated_us"]
        if len(delays) != len(data.queries) or any(type(us) is not int or us < 0 for us in delays):
            raise ValueError("missing original times")
    p95 = pointer_trial.p95(delays)
    summary = {mode: pointer_trial.metrics(rows, mode) for mode in ("short", *ARMS)}
    for mode, item in summary.items():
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
            "gained",
            len(a["gained"]),
            "declined",
            item["absent_declined"],
        )
    eligible = pointer_trial.qualifies(
        summary["selective"], summary["short"], ms=math.ceil(p95 / 1000), failures=0
    )
    print("p95 estimate µs", p95, "· selective eligible", eligible)
    write(
        SCORES,
        dict(
            inputs=digest(INDEX),
            summary=summary,
            cases=rows,
            estimated_us=delays,
            eligible=eligible,
        ),
    )


if __name__ == "__main__":
    trial(sys.argv[1])
