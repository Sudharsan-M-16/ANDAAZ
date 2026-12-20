"""Predeclared position sensitivity test on 17 frozen development requests only."""

import asyncio
import json
import os
import resource
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from scripts.rc2.media import once
from scripts.rc2.trace import verify_turn

from andaaz.alignment import unique_fields
from andaaz.cache import fingerprint
from andaaz.inputs import digest
from andaaz.scene import Choice
from andaaz.strands_local import MODEL, Turn

from .adapter import REVIEWED
from .score import Row, pool, review
from .vision import GRADES, PUBLIC, config, frozen_inputs, interpret, key_for, one, safe

ORDER = "BCA"
INITIAL = "be6c8eb80ca57fb1b8a78c73692445c7138e99e8762b4cf89ed027dbb9bf4bf0"
STUDY = "769aaee039d49a9400cb079fa3fea0029349d72c3fea0004dbd5d0fd5609eb6d"
LOCK = PUBLIC / "order-lock.json"
CAPTURE = PUBLIC / "order-turns.json"
RESULT = PUBLIC / "order-results.json"


def moved[T](items: tuple[T, ...]) -> tuple[T, ...]:
    if len(items) != 3:
        raise ValueError("expected three pictures")
    return tuple(items["ABC".index(i)] for i in ORDER)


def align(answer: str, feature: str | None) -> Row:
    if answer == "unavailable" and feature is None:
        return dict(answer=answer, feature=feature)
    pick = Choice.model_validate(dict(frame=answer, feature=feature))
    original = ORDER["ABC".index(pick.frame)] if pick.frame != "none" else "none"
    return dict(answer=original, feature=pick.feature)


def agreement(old: Row, new: Row) -> tuple[str, Row]:
    a, b = old["answer"], new["answer"]
    if "unavailable" in (a, b):
        return "failed", dict(answer="unavailable", feature=None)
    if a == b and a != "none":
        feature = old["feature"] if old["feature"] == new["feature"] else "uncertain"
        return "same_photo", dict(answer=a, feature=feature)
    if a == b:
        label = "both_abstain"
    elif "none" in (a, b):
        label = "one_abstains"
    else:
        label = "same_slot" if ORDER["ABC".index(a)] == b else "different_photo_and_slot"
    return label, dict(answer="none", feature="uncertain")


def read(path: Path) -> Row:
    return json.loads(path.read_bytes(), object_pairs_hook=unique_fields)


def save(path: Path, obj: Row) -> None:
    once(path, json.dumps(obj, indent=2, allow_nan=False) + "\n")


def plan() -> Row:
    if (
        digest(PUBLIC / "grades.json") != GRADES
        or digest(PUBLIC / "vision-results.json") != STUDY
        or digest(PUBLIC / "property-4b.json") != INITIAL
    ):
        raise ValueError("development study changed")
    cases: list[Row] = []
    for g, old in zip(
        read(PUBLIC / "grades.json")["rows"],
        read(PUBLIC / "property-4b.json")["records"],
        strict=True,
    ):
        hashes = tuple(x["sha256"] for x in g["frames"])
        initial = old["selection"]
        if (
            len(set(hashes)) != 3
            or initial["config"] != config("property")
            or initial["weights"] != REVIEWED[MODEL]
        ):
            raise ValueError("duplicate pictures or changed primary settings")
        verify_turn(
            Turn.model_validate_json(json.dumps(initial["turn"])), g["quote_sha256"], hashes
        )
        key = fingerprint(
            MODEL, REVIEWED[MODEL], config("property"), g["quote_sha256"], list(moved(hashes))
        )
        cases.append(dict(clip=g["clip"], index=g["index"], request=key))
    if len({c["request"] for c in cases}) != 17:
        raise ValueError("incomplete development set")
    return dict(
        study=STUDY,
        primary=INITIAL,
        grades=GRADES,
        slots=ORDER,
        config=config("property"),
        model=MODEL,
        weights=REVIEWED[MODEL],
        cases=cases,
    )


def locked() -> Row:
    expected = plan()
    if read(LOCK) != expected:
        raise ValueError("position study lock changed")
    return expected


async def capture(*, online: bool) -> None:
    spec = locked()
    inputs = frozen_inputs()
    rows: list[Row] = []
    fresh = 0
    start = perf_counter_ns()
    for (clip, index, text, pics), case in zip(inputs, spec["cases"], strict=True):
        rotated = moved(pics)
        if case != dict(clip=clip, index=index, request=key_for(MODEL, "property", text, rotated)):
            raise ValueError("unregistered development request")
        r, reuse = await one(MODEL, "property", text, rotated, online=online)
        fresh += int(not reuse)
        answer, feature = (
            interpret("property", r.raw)
            if r.raw is not None and r.status == "ok"
            else ("unavailable", None)
        )
        rows.append(dict(slot=answer, feature=feature, receipt=safe(r)))
        print(clip, index, r.status, "replay" if reuse else "fresh", flush=True)
    save(CAPTURE, dict(lock=digest(LOCK), records=rows))
    print(
        "fresh",
        fresh,
        "cached",
        len(rows) - fresh,
        "wall_ms",
        (perf_counter_ns() - start) // 1_000_000,
        "python_max_rss_kib",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


def count() -> Row:
    spec, trace = locked(), read(CAPTURE)
    if trace["lock"] != digest(LOCK):
        raise ValueError("wrong order experiment")
    source = read(PUBLIC / "vision-results.json")
    base = source["property-4b"]
    rotated: list[Row] = []
    retained: list[Row] = []
    pairs: list[Row] = []
    turns: list[Turn] = []
    for case, g, old, prior, new in zip(
        spec["cases"],
        read(PUBLIC / "grades.json")["rows"],
        read(PUBLIC / "property-4b.json")["records"],
        base["cases"],
        trace["records"],
        strict=True,
    ):
        r = new["receipt"]
        t = Turn.model_validate_json(json.dumps(r["turn"]))
        hashes = moved(tuple(x["sha256"] for x in g["frames"]))
        if (
            r["key"] != case["request"]
            or r["stage"] != "property"
            or any(r[k] != spec[k] for k in ("config", "weights", "model"))
            or t.image_sha256 != hashes
            or t.quote_sha256 != g["quote_sha256"]
        ):
            raise ValueError("displaced turn")
        if r["status"] == "ok":
            verify_turn(t, g["quote_sha256"], hashes)
            if new["slot"] == "unavailable":
                raise ValueError("missing successful prediction")
        elif (
            r["status"] not in ("timeout", "invalid", "failed")
            or new["slot"] != "unavailable"
            or new["feature"] is not None
        ):
            raise ValueError("invalid failure record")
        turns.append(t)
        now = align(new["slot"], new["feature"])
        label, combined = agreement(old, now)
        pairs.append(
            dict(
                clip=g["clip"],
                index=g["index"],
                original=old["answer"],
                new_slot=new["slot"],
                new_photo=now["answer"],
                outcome=label,
            )
        )
        row = dict(
            target_ms=prior["targets"],
            reference=prior["reference"],
            candidates_ms=[x["at"] for x in g["frames"]],
        )
        for dest, answer in ((rotated, now), (retained, combined)):
            dest.append(review(row, answer, g, classic=False, second=False))
    return dict(
        scope=source["status"],
        original_study=STUDY,
        turns=digest(CAPTURE),
        references=source["references"],
        visible=source["all_visible"],
        missed=source["missed"],
        execution=dict(
            attempts=len(turns),
            sdk_ms=sum(t.elapsed_ms for t in turns),
            median_ms=median(t.elapsed_ms for t in turns),
            inputs=sum(t.input_tokens or 0 for t in turns),
            outputs=sum(t.output_tokens or 0 for t in turns),
        ),
        original=base["totals"],
        pairs=pairs,
        rotated=pool(rotated),
        consistent=pool(retained),
    )


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["prepare"]:
        save(LOCK, plan())
        print("17 fixed BCA requests", digest(LOCK))
    elif sys.argv[1:] in (["verify"], ["run"], ["count"]):
        if sys.argv[1] != "count":
            asyncio.run(capture(online=sys.argv[1] == "run"))
        data = count()
        save(RESULT, data)
        for arm in ("rotated", "consistent"):
            print(arm, data[arm]["totals"])
        print("summary", digest(RESULT))
    else:
        raise SystemExit("choose prepare, run, verify or count")
