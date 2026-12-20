"""Bound the development comparison before dispatch. All scoring runs from receipts only."""

import asyncio
import os
import resource
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter, process_time

from scripts.rc2.media import DEV

from andaaz.inputs import digest
from andaaz.operations import Operation
from andaaz.proof import sha
from andaaz.scoring import error_ms
from andaaz.sequence import Pick
from andaaz.strands_local import MODEL

from . import visibility_policy as policy
from .adapter import REVIEWED
from .events import Row, sample, write
from .navigation import check
from .ordering import read
from .sequence_inputs import operations, plan
from .sequence_trial import GRADE, LABELS, OUTPUT, RESULT, outcome, validate
from .vision import PUBLIC, config, key_for, one, safe

PROTOCOL = "027b08a38b7bd5d200b97682d6f107df926570b600a3848d69bf6f9e3b35c30c"
CONTROLS = "988194b490037f1977372aa1fc48bade7e7dd1752d11ab8f20a9548ff9ecc5c3"
TURNS = "03401e3450a7c7d38ef395df43fd9237cfcc20cc8a8c475b1a441711dc64a415"
LOCK = PUBLIC / "visibility-inputs.json"
CAPTURE = PUBLIC / "visibility-turns.json"
SCORE = PUBLIC / "visibility-scores.json"
type Trial = tuple[Operation, str, tuple[bytes, ...], str]
type Inputs = dict[str, list[Trial]]


def enroll(*, freeze: bool = False) -> Inputs:
    check(PUBLIC / "visibility-protocol.md", PROTOCOL)
    check(OUTPUT, CONTROLS)
    check(RESULT, TURNS)
    manifest = validate()
    schedule: Row = {}
    prepared: Inputs = {}
    for name in DEV:
        pairs = list(plan(name, create=False))
        if [item[0] for item in pairs] != manifest["recordings"][name]:
            raise ValueError("changed six-view study")
        prepared[name] = []
        cases: list[Row] = []
        for op, (prior, _, pics) in zip(operations(name), pairs, strict=True):
            term = op.event.term.casefold()
            key = key_for(MODEL, "visibility", term, pics)
            prepared[name].append((op, term, pics, key))
            cases.append(dict(previous=prior["key"], term=sha(term), key=key, word=op.event.word))
        schedule[name] = cases
    expected = dict(
        protocol=PROTOCOL,
        controls=CONTROLS,
        turns=TURNS,
        grade=GRADE,
        model=MODEL,
        weights=REVIEWED[MODEL],
        config=config("visibility"),
        policy=digest(Path(policy.__file__)),
        runner=digest(Path(__file__)),
        recordings=schedule,
    )
    if freeze:
        write(LOCK, expected)
    if LOCK.is_symlink() or read(LOCK) != expected:
        raise ValueError("changed visibility enrollment")
    keys = {k for group in prepared.values() for _, _, _, k in group}
    print(
        "Registered",
        sum(map(len, prepared.values())),
        "actions",
        len(keys),
        "distinct requests",
        digest(LOCK),
        flush=True,
    )
    return prepared


async def capture(prepared: Inputs, *, live: bool) -> Row:
    start, cpu = perf_counter(), process_time()
    data: Row = {}
    for name, group in prepared.items():
        rows: list[Row] = []
        for op, term, pics, key in group:
            receipt, cache = await one(MODEL, "visibility", term, pics, online=live)
            if key != receipt.key:
                raise ValueError("displaced invocation")
            ratings = None
            if receipt.status == "ok" and receipt.raw is not None:
                ratings = policy.parse(receipt.raw).model_dump()
            rows.append(dict(word=op.event.word, ratings=ratings, trace=safe(receipt)))
            print(
                name,
                len(rows),
                "cached" if cache else "new",
                receipt.status,
                receipt.turn.elapsed_ms,
                "ms",
                flush=True,
            )
        data[name] = rows
    print(
        "wall s",
        round(perf_counter() - start, 3),
        "process CPU s",
        round(process_time() - cpu, 3),
        "peak client KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    write(CAPTURE, dict(enrollment=digest(LOCK), records=data))
    return data


def eligible(arm: Counter[str], controls: dict[str, Counter[str]], losses: Row) -> bool:
    previous = controls["model"]
    return (
        arm["joint"] > max(controls[k]["joint"] for k in ("word", "line", "model"))
        and not any(losses.values())
        and arm["relevant"] * previous["selected"] > previous["relevant"] * arm["selected"]
        and arm["hidden_abstained"] > previous["hidden_abstained"]
        and arm["near"] >= previous["near"]
        and not (arm["failed"] or arm["invalid_reference"] or arm["extra_selected"])
    )


def score(prepared: Inputs, data: Row) -> None:
    controls = read(OUTPUT)
    previous = read(RESULT)["records"]
    grades = read(LABELS)["recordings"]
    totals: dict[str, Counter[str]] = {}
    reports: Row = {}
    for name, group in prepared.items():
        source = sample(name)
        cases: list[Row] = []
        counts: dict[str, Counter[str]] = {}
        for (op, _, _, key), candidate, prior, base, line in zip(
            group,
            data[name],
            previous[name],
            controls["recordings"][name]["cases"],
            grades[name],
            strict=True,
        ):
            if not (
                op.event.word == candidate["word"] == prior["word"] == base["word"]
                and candidate["trace"]["key"] == key
            ):
                raise ValueError("unpaired result")
            j: int | None = base["reference"]
            ref = source.refs[j] if j is not None else None
            comparison = base["scores"].copy()
            old = Pick.model_validate(prior["answer"]) if prior["answer"] else None
            if (old.time(op) if old else None) != comparison["model"]["at"]:
                raise ValueError("different baseline cell")
            ratings = (
                policy.Ratings.model_validate(candidate["ratings"])
                if candidate["ratings"]
                else None
            )
            for arm in policy.POLICIES:
                pick = policy.select(op, ratings, old, arm)
                at = pick.time(op) if pick else None
                distance = error_ms(at, ref) if at is not None and ref and ref.targets else None
                relevant = at is not None and line.split()[op.window.times.index(at)].endswith("+")
                values = outcome(
                    pick,
                    at=at,
                    visible=bool(ref and ref.targets),
                    matched=ref is not None,
                    distance=distance,
                    relevant=relevant,
                    supported=False,
                )
                comparison[arm] = dict(
                    at=at, distance=distance, **{k: v for k, v in values.items() if v}
                )
                counts.setdefault(arm, Counter()).update(values)
                totals.setdefault(arm, Counter()).update(values)
            cases.append(dict(word=op.event.word, reference=j, scores=comparison))
        reports[name] = dict(
            cases=cases, counts={**controls["recordings"][name]["counts"], **counts}
        )
    effects: Row = {}
    for arm, metrics in totals.items():
        gains: Row = {}
        losses: Row = {}
        for base_arm in ("word", "line", "model"):
            gains[base_arm] = []
            losses[base_arm] = []
            for name, report in reports.items():
                for case in report["cases"]:
                    s = case["scores"]
                    if bool(s[arm].get("joint")) != bool(s[base_arm].get("joint")):
                        target = gains if s[arm].get("joint") else losses
                        target[base_arm].append([name, case["reference"]])
        keep = eligible(metrics, controls["totals"], losses)
        effects[arm] = dict(eligible=keep, gains=gains, losses=losses)
        print(arm, dict(metrics), "eligible", keep)
    write(
        SCORE,
        dict(
            enrollment=digest(LOCK),
            turns=digest(CAPTURE),
            origin="provisional-ai",
            recordings=reports,
            totals={**controls["totals"], **totals},
            effects=effects,
        ),
    )


def main(action: str) -> None:
    if action not in ("freeze", "check", "run", "replay", "score"):
        raise ValueError("unknown comparison phase")
    inputs = enroll(freeze=action == "freeze")
    if action in ("run", "replay", "score"):
        captured = asyncio.run(capture(inputs, live=action == "run"))
        if action == "score":
            score(inputs, captured)


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1] if len(sys.argv) == 2 else "")
