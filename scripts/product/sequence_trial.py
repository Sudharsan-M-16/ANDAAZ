"""Locked, one-turn development study. No API credentials, cloud or holdout path."""

import asyncio
import os
import resource
import sys
from collections import Counter
from time import perf_counter, process_time

from scripts.rc2.media import DEV

from andaaz.evidence import MAX_CUES
from andaaz.scoring import SLACK, error_ms
from andaaz.sequence import FACTS, SLOTS, Feature, Pick, parse
from andaaz.strands_local import MODEL

from .event_score import GRADING, INVENTORY, REVIEW, evidence
from .events import OUT, Row, sample, write
from .navigation import check
from .ordering import read
from .sequence_inputs import INPUTS, PROTOCOL, operations, plan
from .sheets import EVENTS
from .vision import PUBLIC, config, one, safe

GRADE = "8b017455b476ffdae67123ec98ea2d5c22d87eab4e138c4dea030728db9f576f"
LABELS = PUBLIC / "sequence-grades.json"
RESULT = PUBLIC / "sequence-turns.json"
OUTPUT = PUBLIC / "sequence-scores.json"


def validate() -> Row:
    check(PUBLIC / "sequence-protocol.md", PROTOCOL)
    check(LABELS, GRADE)
    check(OUT, EVENTS)
    check(REVIEW, GRADING)
    check(INVENTORY, read(REVIEW)["inventory"])
    grading = read(LABELS)
    check(INPUTS, grading["inputs"])
    request = read(INPUTS)
    if (
        request["protocol"] != PROTOCOL
        or request["inference"] != config("sequence")
        or tuple(request["recordings"]) != DEV
        or grading["origin"] != "provisional-ai"
    ):
        raise ValueError("incompatible trial")
    previous = read(PUBLIC / "operation-scores.json")
    check(PUBLIC / "operation-scores.json", request["operations"])
    keys: set[str] = set()
    for name in DEV:
        nav = read(OUT)["recordings"][name]["navigation"]
        keep = evidence(
            name, nav, read(INVENTORY)["recordings"][name], read(REVIEW)["recordings"][name]
        )
        labels = grading["recordings"][name]
        inputs = request["recordings"][name]
        arm = previous["recordings"][name]["arms"]["combined"]
        refs = {w: j for j, w in enumerate(arm["matches"])}
        facts: dict[int, str] = {}
        for i, (r, line) in enumerate(zip(inputs, labels, strict=True)):
            if (
                len(line.split()) != 6
                or r["page"] != i // MAX_CUES + 1
                or len(r["images"]) != 3
                or r["word"] != arm["words"][i]
                or r["key"] in keys
            ):
                raise ValueError("invalid request enrollment")
            keys.add(r["key"])
            j = refs.get(r["word"])
            for t, cell in zip(r["times"], line.split(), strict=True):
                codes = cell.removesuffix("+")
                if t in facts and facts[t] != codes:
                    raise ValueError("inconsistent shared frame")
                facts[t] = codes
                if codes != "-" and (not codes or any(c not in grading["symbols"] for c in codes)):
                    raise ValueError("invalid property")
                if j is not None and (j, t) in keep and keep[j, t] != cell.endswith("+"):
                    raise ValueError(f"changed relevance {name} {j} {t}")
                if cell.endswith("+") and (
                    j is None or not nav["adaptive6"]["cases"][j]["visible"]
                ):
                    raise ValueError("false grade on extra or hidden operation")
        print(name, len(inputs), "eligible", len(facts), "distinct pictures")
    if len(keys) != 43:
        raise ValueError("expected all registered operations")
    return request


async def run(*, online: bool) -> None:
    request = validate()
    prepared = {name: list(plan(name, create=False)) for name in DEV}
    if any([r for r, _, _ in prepared[name]] != request["recordings"][name] for name in DEV):
        raise ValueError("changed question or image order")
    start, cpu = perf_counter(), process_time()
    results: Row = {}
    for name in DEV:
        rows: list[Row] = []
        for r, text, pics in prepared[name]:
            receipt, cached = await one(MODEL, "sequence", text, pics, online=online)
            if receipt.key != r["key"]:
                raise ValueError("wrong inference key")
            answer = (
                parse(receipt.raw) if receipt.raw is not None and receipt.status == "ok" else None
            )
            rows.append(
                dict(
                    word=r["word"],
                    answer=answer.model_dump() if answer else None,
                    trace=safe(receipt),
                )
            )
            print(
                name,
                r["page"],
                len(rows),
                "cached" if cached else "new",
                receipt.status,
                receipt.turn.elapsed_ms,
                "ms",
                flush=True,
            )
        results[name] = rows
    print(
        "seconds wall",
        round(perf_counter() - start, 3),
        "process CPU s",
        round(process_time() - cpu, 3),
        "peak process KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    write(RESULT, dict(grade=GRADE, records=results))


def outcome(
    pick: Pick | None,
    *,
    at: int | None,
    visible: bool,
    matched: bool,
    distance: int | None,
    relevant: bool,
    supported: bool,
) -> dict[str, int]:
    failed = pick is None
    selected = at is not None
    caption = bool(pick and pick.feature != "unknown")
    hidden = matched and not visible
    withheld = not selected and not failed
    exact = selected and distance == 0 and visible
    joint = exact and relevant
    return {
        key: int(flag)
        for key, flag in dict(
            proposed=True,
            visible=visible,
            hidden=hidden,
            extra=not matched,
            selected=selected,
            hidden_selected=selected and hidden,
            extra_selected=selected and not matched,
            failed=failed,
            abstained=withheld,
            hidden_abstained=hidden and withheld,
            visible_abstained=visible and withheld,
            exact=exact,
            near=visible and distance is not None and distance <= SLACK,
            relevant=visible and selected and relevant,
            joint=joint,
            described=caption,
            supported=caption and supported,
            unsupported=caption and not supported,
            useful=joint and caption and supported,
            invalid_reference=selected and (pick is None or pick.cell == "none"),
        ).items()
    }


def score() -> None:
    # Recompute the exact redacted records from local SDK receipts. once() rejects
    # any change, including an edited answer under an otherwise intact input key.
    asyncio.run(run(online=False))
    manifest = validate()
    result = read(RESULT)
    if result["grade"] != GRADE:
        raise ValueError("wrong trial")
    labels = read(LABELS)
    totals: dict[str, Counter[str]] = {}
    detail: Row = {}
    for name in DEV:
        source = sample(name)
        selected = read(PUBLIC / "operation-scores.json")["recordings"][name]["arms"]["combined"]
        refs = {w: j for j, w in enumerate(selected["matches"])}
        counts: dict[str, Counter[str]] = {}
        rows: list[Row] = []
        for op, request, answer, grades in zip(
            operations(name),
            manifest["recordings"][name],
            result["records"][name],
            labels["recordings"][name],
            strict=True,
        ):
            event = op.event
            line = source.lines[event.line]
            times = op.window.times
            if (
                list(times) != request["times"]
                or answer["trace"]["key"] != request["key"]
                or answer["word"] != event.word
                or (answer["trace"]["status"] == "ok") != (answer["answer"] is not None)
            ):
                raise ValueError("displaced result")
            j = refs.get(event.word)
            ref = source.refs[j] if j is not None else None
            picks: dict[str, Pick | None] = {"speech": Pick(cell="none", feature="unknown")}
            for arm, center in (
                ("word", event.at_ms + event.end_ms),
                ("line", line.start_ms + line.end_ms),
            ):
                idx = min(range(len(times)), key=lambda i, c=center: abs(times[i] * 2 - c))
                picks[arm] = Pick(cell=SLOTS[idx], feature="unknown")
            picks["model"] = (
                Pick.model_validate(answer["answer"]) if answer["answer"] is not None else None
            )
            scores: Row = {}
            for key, p in picks.items():
                at = p.time(op) if p else None
                code = grades.split()[times.index(at)] if at is not None else "-"
                features: list[Feature] = [
                    labels["symbols"][c] for c in code.rstrip("+") if c != "-"
                ]
                dist = error_ms(at, ref) if ref and ref.targets and at is not None else None
                r = outcome(
                    p,
                    at=at,
                    visible=bool(ref and ref.targets),
                    matched=j is not None,
                    distance=dist,
                    relevant=code.endswith("+"),
                    supported=bool(p and p.feature in features),
                )
                counts.setdefault(key, Counter()).update(r)
                totals.setdefault(key, Counter()).update(r)
                scores[key] = dict(at=at, distance=dist, **{k: v for k, v in r.items() if v})
                if p and p.feature not in FACTS:
                    raise ValueError("unknown property")
            rows.append(dict(word=event.word, reference=j, scores=scores))
        detail[name] = dict(cases=rows, counts=counts)
        for key, c in counts.items():
            print(
                name,
                key,
                "selected/exact/near/relevant/joint/hidden abstained/supported/described/useful",
                *[
                    c[k]
                    for k in (
                        "selected",
                        "exact",
                        "near",
                        "relevant",
                        "joint",
                        "hidden_abstained",
                        "supported",
                        "described",
                        "useful",
                    )
                ],
            )
    losses = {
        arm: [
            [name, r["reference"]]
            for name, data in detail.items()
            for r in data["cases"]
            if r["scores"][arm].get("joint") and not r["scores"]["model"].get("joint")
        ]
        for arm in ("word", "line")
    }
    for a, total in totals.items():
        print(a, dict(total))
    print("Joint losses relative to each nearest control", losses)
    write(
        OUTPUT,
        dict(origin="provisional-ai", grade=GRADE, recordings=detail, totals=totals, losses=losses),
    )


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["validate"]:
        validate()
    elif sys.argv[1:] in (["run"], ["replay"]):
        asyncio.run(run(online=sys.argv[1] == "run"))
    elif sys.argv[1:] == ["score"]:
        score()
    else:
        raise SystemExit("Expected validate, run, replay or score")
