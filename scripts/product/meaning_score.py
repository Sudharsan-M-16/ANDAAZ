"""Score every development query against fixed, ordered source rows."""

import json
import random
import subprocess
import unicodedata
from collections import Counter
from collections.abc import Iterable
from itertools import permutations

import numpy as np

from andaaz.meaning import Matrix, ordered, rank

from .meaning_inputs import DECODERS, LANGS, SCRIPTS, Inputs, Row

type Vectors = dict[tuple[str, str], Matrix]


def tokens(text: str) -> set[str]:
    norm = unicodedata.normalize("NFC", text).casefold()
    return set("".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in norm).split())


def literal(documents: list[set[str]], text: str) -> list[int]:
    query = tokens(text)
    scores = [len(query & terms) / max(1, len(query | terms)) for terms in documents]
    return [i for i in sorted(range(len(documents)), key=lambda i: -scores[i]) if scores[i] > 0][:5]


def stats(positions: list[int]) -> Row:
    return dict(n=len(positions), first=positions.count(1), top5=sum(x != 0 for x in positions))


def parallel(data: Inputs, table: Vectors) -> Row:
    report: Row = {}
    for a, b in permutations(LANGS, 2):
        corpus = data.clean[b]
        ids = sorted(corpus, key=int)
        index = np.vstack([table["query", corpus[i]] for i in ids])
        terms = [tokens(corpus[i]) for i in ids]
        samples = data.recognized[a]
        for method, source in [
            ("clean", data.clean[a]),
            ("paired", {k: data.clean[a][k] for k in samples["small"]}),
            *((name, samples[name]) for name in DECODERS),
        ]:
            rows: list[Row] = []
            for k in sorted(source, key=int):
                if k not in corpus:
                    continue
                text = source[k]
                sparse = literal(terms, text)
                dense = [i for i, _ in rank(index, table["query", text])] if text.strip() else []
                target = ids.index(k)
                rows.append(
                    dict(
                        id=k,
                        literal=sparse,
                        dense=dense,
                        ranks=[
                            hits.index(target) + 1 if target in hits else 0
                            for hits in (sparse, dense)
                        ],
                        empty=not bool(text.strip()),
                    )
                )
            report[f"{a}-{b}-{method}"] = dict(
                ids=ids,
                missing=sorted(source.keys() - corpus.keys(), key=int),
                literal=stats([r["ranks"][0] for r in rows]),
                dense=stats([r["ranks"][1] for r in rows]),
                lost=[r["id"] for r in rows if r["ranks"][0] and not r["ranks"][1]],
                rows=rows,
            )
    return report


def control(data: Inputs) -> list[list[list[int]]]:
    payload = dict(
        shelf=data.shelf.model_dump(), tasks=[dict(book=s.book, text=s.text) for s in data.queries]
    )
    raw = subprocess.check_output(
        ["node", "scripts/product/meaning_control.mjs"],
        input=json.dumps(payload).encode(),
        timeout=20,
    )
    out: list[list[list[int]]] = json.loads(raw)
    if len(out) != len(data.queries):
        raise ValueError("missing control")
    return out


def cooking(data: Inputs, table: Vectors, existing: list[list[list[int]]]) -> list[Row]:
    rows: list[Row] = []
    corpus = [
        (b, line, q.line.text)
        for b, c in enumerate(data.shelf.chapters)
        for line, q in enumerate(c.quotes)
    ]
    index = np.vstack([table["passage", t] for _, _, t in corpus])
    for s, controls in zip(data.queries, existing, strict=True):
        labels = [
            i for i, (book, line, _) in enumerate(corpus) if book == s.book and line in s.labels
        ]
        if len(labels) != len(s.labels):
            raise ValueError("changed labels")
        for scope, prior in zip(("single", "archive"), controls, strict=True):
            if scope == "single" and s.book < 0:
                continue
            candidates = [
                i for i, (b, _, _) in enumerate(corpus) if b == s.book or scope == "archive"
            ]
            if not set(prior) <= set(candidates):
                raise ValueError("out-of-scope result")
            ranked = rank(index[candidates], table["query", s.text])
            dense = [candidates[i] for i, _ in ranked]
            merged = ordered(prior, dense, len(corpus))
            rows.append(
                dict(
                    key=s.key,
                    language=s.language,
                    group=s.group,
                    scope=scope,
                    book=s.book,
                    intent=s.intent,
                    labels=labels,
                    concept=prior,
                    dense=dense,
                    fill=merged,
                    score_ppm=[n for _, n in ranked],
                )
            )
    return rows


def summary(rows: Iterable[Row]) -> Row:
    group = list(rows)
    report: Row = dict(n=len(group), targets=sum(len(r["labels"]) for r in group))
    for method in ("concept", "dense", "fill"):
        values: Counter[str] = Counter(
            returned=0, any_hit=0, first=0, recovered=0, lost=0, suggestions=0
        )
        lost: list[str] = []
        gained: list[str] = []
        for row in group:
            target = set(row["labels"])
            results = row[method]
            baseline = target.intersection(row["concept"])
            hits = target.intersection(results)
            values.update(
                returned=int(bool(results)),
                any_hit=int(bool(hits)),
                first=int(bool(results) and results[0] in target),
                recovered=len(hits),
                lost=len(baseline - hits),
                suggestions=len(results),
            )
            if baseline - hits:
                lost.append(row["key"])
            if hits - baseline:
                gained.append(row["key"])
        report[method] = dict(values) | {"lost_ids": lost, "gained_ids": gained}
    return report


def interval(rows: list[Row]) -> list[float]:
    names = sorted({r["intent"] for r in rows})
    groups = [summary(r for r in rows if r["intent"] == name) for name in names]
    if not groups or any(r["targets"] == 0 for r in groups):
        raise ValueError("need registered intent labels")
    rng = random.Random(20261219)
    rates: list[float] = []
    for _ in range(2000):
        selected = rng.choices(groups, k=len(groups))
        change = sum(r["fill"]["recovered"] - r["concept"]["recovered"] for r in selected)
        rates.append(round(change / sum(r["targets"] for r in selected), 6))
    return [sorted(rates)[i] for i in (49, 1949)]


def compare(rows: list[Row], latency: int) -> Row:
    if len(rows) != 196:
        raise ValueError("incomplete probe study")
    report: Row = {"absent": summary(r for r in rows if r["group"] == "absent")}
    for scope in ("single", "archive"):
        all_rows = [r for r in rows if r["scope"] == scope and r["group"] != "absent"]
        related = [r for r in all_rows if r["group"] == "related"]
        report[scope] = dict(
            legacy=summary(r for r in all_rows if r["group"] == "legacy"),
            related=summary(related),
            delta=interval(related),
            languages={
                lang: summary(r for r in related if r["language"] == lang) for lang in SCRIPTS
            },
            recordings=[summary(r for r in related if r["book"] == b) for b in range(3)],
        )
    no_loss = all(
        not report[s][g]["fill"]["lost"]
        for s in ("single", "archive")
        for g in ("legacy", "related")
    )
    report["opt_in"] = (
        no_loss
        and latency <= 500000
        and all(
            sum(bool(r["fill"]["gained_ids"]) for r in report[s]["recordings"]) >= 2
            and any(
                report[s]["languages"][lang]["fill"]["gained_ids"]
                for lang in SCRIPTS
                if lang != "en"
            )
            for s in ("single", "archive")
        )
    )
    report["automatic"] = False
    return report
