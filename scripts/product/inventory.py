"""Can a blind property list invalidate an unsupported caption? Development data only."""

import argparse
import asyncio
import hashlib
import json
import os
import resource
from statistics import median
from time import perf_counter_ns

from scripts.rc2.trace import verify_turn

from andaaz.cache import fingerprint
from andaaz.inputs import digest
from andaaz.proof import sha
from andaaz.strands_local import MODEL, Turn

from .adapter import LARGE_MODEL, REVIEWED
from .inventory_contract import QUESTION, Inventory, parse
from .ordering import STUDY, read, save
from .score import Row, pool
from .vision import GRADES, PUBLIC, config, frozen_inputs, one, safe

LOCK = PUBLIC / "inventory-lock.json"
REPORT = PUBLIC / "inventory-results.json"
MODELS = {"4b": MODEL, "8b": LARGE_MODEL}
STAGE = "inventory"


def photos() -> dict[tuple[str, int, int], str]:
    if digest(PUBLIC / "grades.json") != GRADES or digest(PUBLIC / "vision-results.json") != STUDY:
        raise ValueError("pregraded development study changed")
    rows = read(PUBLIC / "grades.json")["rows"]
    study = read(PUBLIC / "vision-results.json")
    images = {(g["clip"], g["index"], f["at"]): f["sha256"] for g in rows for f in g["frames"]}
    chosen = {
        (r["recording"], r["index"], r["at"])
        for key in MODELS
        for r in study["property-" + key]["cases"]
        if r["shown"] is not None
    }
    subset = {k: images[k] for k in chosen}
    if len(rows) != 17 or len(images) != 51 or len(subset) != 20 or len(set(subset.values())) != 20:
        raise ValueError("unexpected request population")
    return subset


def plan() -> Row:
    return dict(
        protocol=digest(PUBLIC / "inventory-protocol.md"),
        grades=GRADES,
        base=STUDY,
        weights={k: REVIEWED[m] for k, m in MODELS.items()},
        stage=STAGE,
        config=config("inventory"),
        text=sha(QUESTION),
        photos=sorted(photos().values()),
    )


def locked() -> Row:
    spec = plan()
    if read(LOCK) != spec:
        raise ValueError("image-only experiment changed")
    return spec


async def run(size: str, *, online: bool) -> None:
    spec = locked()
    name = MODELS[size]
    inputs = {
        hashlib.sha256(b).hexdigest(): b for _, _, _, pictures in frozen_inputs() for b in pictures
    }
    if not set(spec["photos"]).issubset(inputs):
        raise ValueError("absent original frame")
    records: list[Row] = []
    new = 0
    start = perf_counter_ns()
    for file in spec["photos"]:
        r, reuse = await one(name, "inventory", QUESTION, (inputs[file],), online=online)
        new += int(not reuse)
        result = (
            parse(r.raw).model_dump(mode="json") if r.status == "ok" and r.raw is not None else None
        )
        records.append(dict(receipt=safe(r), result=result))
        print(size, len(records), r.status, "cache" if reuse else "fresh", flush=True)
    save(PUBLIC / f"inventory-{size}.json", dict(lock=digest(LOCK), records=records))
    print(
        "fresh",
        new,
        "cached",
        len(records) - new,
        "wall_ms",
        (perf_counter_ns() - start) // 1_000_000,
        "python_max_rss_kib",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


def recount(size: str, spec: Row) -> tuple[dict[str, frozenset[str]], Row]:
    capture = read(PUBLIC / f"inventory-{size}.json")
    if capture["lock"] != digest(LOCK):
        raise ValueError("different inventory lock")
    name = MODELS[size]
    counts: dict[str, frozenset[str]] = {}
    times: list[int] = []
    errors = tin = tout = 0
    for file, item in zip(spec["photos"], capture["records"], strict=True):
        r = item["receipt"]
        turn = Turn.model_validate_json(json.dumps(r["turn"]))
        model = spec["weights"][size]
        key = fingerprint(name, model, spec["config"], spec["text"], [file])
        if (
            r["key"] != key
            or r["stage"] != STAGE
            or r["model"] != name
            or r["weights"] != model
            or r["config"] != spec["config"]
            or turn.image_sha256 != (file,)
            or turn.quote_sha256 != spec["text"]
        ):
            raise ValueError("displaced image or prompt")
        if r["status"] == "ok":
            verify_turn(turn, sha(QUESTION), (file,))
            output = Inventory.model_validate_json(json.dumps(item["result"]))
            counts[file] = frozenset(output.features)
        else:
            if r["status"] not in ("timeout", "invalid", "failed") or item["result"] is not None:
                raise ValueError("invalid failure")
            counts[file] = frozenset()
            errors += 1
        times.append(turn.elapsed_ms)
        tin += turn.input_tokens or 0
        tout += turn.output_tokens or 0
    return counts, dict(
        turns=len(times),
        failures=errors,
        ms=sum(times),
        median_ms=median(times),
        available_input_tokens=tin,
        available_output_tokens=tout,
    )


def filter_case(prior: Row, features: frozenset[str]) -> Row:
    if prior["shown"] is not None and prior["shown"] not in features:
        return prior | {"shown": None, "phrase_supported": None}
    return prior.copy()


def compare(original: list[Row], checked: list[Row], retained: list[Row], failures: int) -> Row:
    lost_checked = lost_original = blocked = 0
    for r, c, f in zip(original, checked, retained, strict=True):
        if f != r and f != r | {"shown": None, "phrase_supported": None}:
            raise ValueError("caption check changed the decision")
        lost_checked += int(c["phrase_supported"] is True and f["shown"] is None)
        lost_original += int(r["phrase_supported"] is True and f["shown"] is None)
        blocked += int(r["phrase_supported"] is False and f["shown"] is None)
    raw, prior, last = (pool(rows) for rows in (original, checked, retained))
    accept = (
        not failures
        and not lost_checked
        and not lost_original
        and last["totals"]["unsupported"] < prior["totals"]["unsupported"]
        and last["totals"]["useful_exact"]
        >= max(prior["totals"]["useful_exact"], raw["totals"]["useful_exact"])
    )
    return dict(
        totals=last["totals"],
        per_recording=last["per_recording"],
        omit_one_recording=last["omit_one_recording"],
        lost_checked=lost_checked,
        lost_original=lost_original,
        blocked_errors=blocked,
        kept=[i for i, f in enumerate(retained) if f["shown"] is not None],
        eligible_for_followup=accept,
    )


def score() -> Row:
    spec = locked()
    images = photos()
    base = read(PUBLIC / "vision-results.json")
    outputs = {s: recount(s, spec) for s in MODELS}
    rows: dict[str, Row] = {}
    for size in MODELS:
        arm = "property-" + size
        original = base[arm]["cases"]
        checked = base[arm + "-verified"]["cases"]
        for name, group in (("4b", ("4b",)), ("8b", ("8b",)), ("intersection", ("4b", "8b"))):
            projected: list[Row] = []
            for r in original:
                visible: frozenset[str] = frozenset()
                if r["shown"] is not None:
                    image = images[(r["recording"], r["index"], r["at"])]
                    visible = outputs[group[0]][0][image]
                    for other in group[1:]:
                        visible &= outputs[other][0][image]
                projected.append(filter_case(r, visible))
            stats = compare(
                original, checked, projected, sum(outputs[k][1]["failures"] for k in group)
            )
            if len(group) > 1:
                stats["eligible_for_followup"] = False
            rows[size + "-" + name] = stats
    return dict(
        scope="Provisional AI-assisted development only",
        lock=digest(LOCK),
        references=base["references"],
        all_visible=base["all_visible"],
        missed=len(base["missed"]),
        execution={k: v[1] for k, v in outputs.items()},
        arms=rows,
    )


if __name__ == "__main__":
    os.umask(0o077)
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("freeze", "run-4b", "run-8b", "verify", "score"))
    step = ap.parse_args().step
    if step == "freeze":
        save(LOCK, plan())
        print("Registered images", len(locked()["photos"]), digest(LOCK))
    elif step.startswith("run-"):
        asyncio.run(run(step[4:], online=True))
    else:
        if step == "verify":
            for size in MODELS:
                asyncio.run(run(size, online=False))
        result = score()
        save(REPORT, result)
        print("Execution", result["execution"])
        for arm, stats in result["arms"].items():
            n = stats["totals"]
            print(
                arm,
                "supported",
                n["supported"],
                "/",
                n["displayed"],
                "useful_exact",
                n["useful_exact"],
                "lost",
                stats["lost_original"],
                "followup",
                stats["eligible_for_followup"],
            )
        print(digest(REPORT))
