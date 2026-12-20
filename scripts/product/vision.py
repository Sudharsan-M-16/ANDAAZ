"""Run only pregraded development requests. Every cached result must bind the exact turn."""

import asyncio
import hashlib
import json
import os
import resource
import sys
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns
from typing import Literal

from pydantic import Field
from scripts.rc2.media import BASE, DEV, DOCS, once
from scripts.rc2.trace import verify_turn
from scripts.rc2.trial import trial_requests

from andaaz import scene, sequence
from andaaz.alignment import MAX_RESPONSE_BYTES, TIMEOUT_SECONDS, parse_answer, unique_fields
from andaaz.cache import fingerprint
from andaaz.contracts import Decision, Digest, Record, Visual
from andaaz.inputs import digest
from andaaz.media import frame_path, read_image
from andaaz.proof import sha
from andaaz.strands_local import (
    CONTEXT,
    MAX_TOKENS,
    MODEL,
    SYSTEM,
    Turn,
)

from . import (
    anchor_contract,
    bracket_policy,
    expansion,
    inventory_contract,
    pointers,
    visibility_policy,
)
from .adapter import LARGE_MODEL, REVIEWED, dispatch, local_identity

PUBLIC = Path("docs/evaluation/product")
PRIVATE = Path("artifacts/product/turns")
GRADES = "fb83362bb7165428d9d2f8800317775a1ba5a81c11f6806bf03c863f67421795"
Stage = Literal[
    "classic",
    "property",
    "verify",
    "anchors",
    "inventory",
    "sequence",
    "visibility",
    "pointers",
    "brackets",
    "expansion",
]
Plan = Literal["classic-8b", "property-4b", "property-8b"]
PLANS: dict[Plan, tuple[str, Stage]] = {
    "property-4b": (MODEL, "property"),
    "property-8b": (LARGE_MODEL, "property"),
    "classic-8b": (LARGE_MODEL, "classic"),
}
SETTINGS: dict[Stage, tuple[str, type[Record]]] = {
    "expansion": (expansion.SYSTEM, expansion.Forms),
    "brackets": (bracket_policy.SYSTEM, bracket_policy.Verdict),
    "pointers": (pointers.SYSTEM, pointers.Pointers),
    "visibility": (visibility_policy.SYSTEM, visibility_policy.Ratings),
    "sequence": (sequence.SYSTEM, sequence.Pick),
    "inventory": (inventory_contract.SYSTEM, inventory_contract.Inventory),
    "anchors": (anchor_contract.SYSTEM, anchor_contract.Indices),
    "classic": (SYSTEM, Decision),
    "property": (scene.SYSTEM, scene.Choice),
    "verify": (scene.VERIFY, scene.Check),
}
QUESTIONS: dict[Stage, str] = {
    "expansion": expansion.QUESTION,
    "brackets": bracket_policy.QUESTION,
    "visibility": visibility_policy.QUESTION,
    "pointers": pointers.QUESTION,
}


class Receipt(Record):
    key: Digest
    model: str
    weights: Digest
    stage: Stage
    config: Digest
    turn: Turn
    status: Literal["ok", "invalid", "timeout", "failed"]
    raw: str | None = Field(max_length=MAX_RESPONSE_BYTES)


def config(stage: Stage) -> str:
    system, schema = SETTINGS[stage]
    return fingerprint(
        "local-trial-v1",
        stage,
        system,
        schema.model_json_schema(),
        version("strands-agents"),
        version("ollama"),
        CONTEXT,
        MAX_TOKENS,
        TIMEOUT_SECONDS,
        0,
        *((QUESTIONS[stage],) if stage in QUESTIONS else ()),
        *(("utf8-json",) if stage in {"pointers", "expansion"} else ()),
    )


def interpret(stage: Stage, raw: str) -> tuple[str, str | None]:
    if stage == "expansion":
        expansion.parse(raw)
        return "parsed", None
    if stage == "brackets":
        bracket_policy.parse(raw)
        return "parsed", None
    if stage == "pointers":
        pointers.parse(raw)
        return "parsed", None
    if stage == "visibility":
        visibility_policy.parse(raw)
        return "parsed", None
    if stage == "sequence":
        pick = sequence.parse(raw)
        return pick.cell, pick.feature
    if stage == "inventory":
        inventory_contract.parse(raw)
        return "parsed", None
    if stage == "anchors":
        anchor_contract.parse(raw)
        return "parsed", None
    if stage == "classic":
        choice = parse_answer(raw)
        if isinstance(choice, Visual):
            return choice.frame_id, choice.observation
        return "none", None
    result = scene.parsed(raw, verification=stage == "verify")
    if isinstance(result, scene.Check):
        return result.visible, None
    return result.frame, result.feature


def key_for(name: str, stage: Stage, text: str, pics: tuple[bytes, ...]) -> str:
    count = {
        "expansion": 0,
        "brackets": 3,
        "anchors": 0,
        "verify": 1,
        "inventory": 1,
        "classic": 3,
        "property": 3,
        "sequence": 3,
        "visibility": 3,
        "pointers": 0,
    }
    if len(pics) != count[stage]:
        raise ValueError("wrong number of images")
    return fingerprint(
        name,
        REVIEWED[name],
        config(stage),
        sha(text),
        [hashlib.sha256(p).hexdigest() for p in pics],
    )


def verify(r: Receipt, name: str, stage: Stage, text: str, pics: tuple[bytes, ...]) -> None:
    hashes = tuple(hashlib.sha256(p).hexdigest() for p in pics)
    t = r.turn
    if (
        r.key != key_for(name, stage, text, pics)
        or r.model != name
        or r.weights != REVIEWED[name]
        or r.stage != stage
        or r.config != config(stage)
        or t.quote_sha256 != sha(text)
        or t.image_sha256 != hashes
        or (r.raw is not None and sha(r.raw) != t.raw_sha256)
    ):
        raise ValueError("receipt belongs to different inputs")
    if r.status == "ok":
        if r.raw is None:
            raise ValueError("successful receipt missing raw response")
        verify_turn(t, sha(text), hashes)
        interpret(stage, r.raw)


def record_file(path: Path) -> Receipt:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8192:
        raise ValueError("receipt is not a small regular file")
    data = path.read_bytes()
    json.loads(data, object_pairs_hook=unique_fields)
    return Receipt.model_validate_json(data)


async def one(
    name: str, stage: Stage, text: str, pics: tuple[bytes, ...], *, online: bool
) -> tuple[Receipt, bool]:
    key = key_for(name, stage, text, pics)
    path = PRIVATE / f"{key}.json"
    reservation = PRIVATE / f"reserved-{key}"
    if any(p.is_symlink() for p in (path, reservation, *path.parents)):
        raise ValueError("unsafe receipt path")
    if path.exists():
        result = record_file(path)
        if not reservation.is_file() or reservation.read_text() != key:
            raise ValueError("receipt reservation mismatch")
        verify(result, name, stage, text, pics)
        return result, True
    if not online:
        raise ValueError("offline mode requires a complete local receipt")
    if reservation.exists():
        raise ValueError("interrupted reservation needs manual review")
    identity = local_identity(name)
    if identity.digest != REVIEWED[name] or identity.route != "strands-agents 1.70.0 / Ollama":
        raise ValueError("unapproved SDK or weights")
    PRIVATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with reservation.open("x") as f:
        f.write(key)
        f.flush()
        os.fsync(f.fileno())
    calls: list[Turn] = []
    status: Literal["ok", "invalid", "timeout", "failed"] = "failed"
    raw = None
    try:
        async with asyncio.timeout(TIMEOUT_SECONDS):
            answer = await dispatch(
                name,
                text,
                pics,
                *SETTINGS[stage],
                calls,
                task=QUESTIONS.get(stage),
                structured=stage in {"pointers", "expansion"},
            )
        if len(answer.encode()) > MAX_RESPONSE_BYTES:
            raise ValueError("bad response size")
        raw = answer
        interpret(stage, answer)
        status = "ok"
    except (ValueError, RecursionError):
        status = "invalid"
    except TimeoutError:
        status = "timeout"
    except OSError:
        status = "failed"
    if len(calls) != 1:
        raise ValueError("no SDK receipt, inspect reservation before continuing")
    result = Receipt(
        key=key,
        model=name,
        weights=REVIEWED[name],
        stage=stage,
        config=config(stage),
        turn=calls[0],
        status=status,
        raw=raw,
    )
    once(path, result.model_dump_json())
    verify(result, name, stage, text, pics)
    return result, False


def safe(r: Receipt) -> dict[str, object]:
    return {**r.model_dump(exclude={"raw"}), "receipt_sha256": digest(PRIVATE / f"{r.key}.json")}


def frozen_inputs() -> list[tuple[str, int, str, tuple[bytes, ...]]]:
    file = PUBLIC / "grades.json"
    if digest(file) != GRADES:
        raise ValueError("pregrades changed")
    data = json.loads(file.read_bytes())
    if digest(DOCS / "sdk-trace.json") != data["trace"]:
        raise ValueError("retained request trace changed")
    rows = iter(data["rows"])
    inputs: list[tuple[str, int, str, tuple[bytes, ...]]] = []
    for name in DEV:
        for i, request in enumerate(trial_requests(name)):
            row = next(rows)
            if (name, i, sha(request.line.text)) != (
                row["clip"],
                row["index"],
                row["quote_sha256"],
            ):
                raise ValueError("wrong cue")
            photos = tuple(read_image(frame_path(BASE / name, t)) for t in request.times)
            if [
                (hashlib.sha256(p).hexdigest(), t)
                for p, t in zip(photos, request.times, strict=True)
            ] != [(f["sha256"], f["at"]) for f in row["frames"]]:
                raise ValueError("wrong image")
            inputs.append((name, i, request.line.text, photos))
    if len(inputs) != 17 or next(rows, None) is not None:
        raise ValueError("incomplete trial")
    return inputs


async def run(plan: Plan, *, online: bool) -> None:
    name, stage = PLANS[plan]
    requests = frozen_inputs()
    results: list[dict[str, object]] = []
    start = perf_counter_ns()
    fresh = cached = 0
    for clip, index, text, images in requests:
        first, reuse = await one(name, stage, text, images, online=online)
        cached += int(reuse)
        fresh += int(not reuse)
        answer, feature = (
            interpret(stage, first.raw)
            if first.raw is not None and first.status == "ok"
            else ("unavailable", None)
        )
        row: dict[str, object] = dict(
            clip=clip,
            index=index,
            selection=safe(first),
            answer=answer,
            feature=feature,
            review=None,
            visible=None,
        )
        if stage == "property" and feature is not None and feature != "uncertain":
            choice = scene.Choice.model_validate({"frame": answer, "feature": feature})
            check, reuse = await one(
                name,
                "verify",
                scene.WORDING[choice.feature],
                (images["ABC".index(answer)],),
                online=online,
            )
            cached += int(reuse)
            fresh += int(not reuse)
            row["review"] = safe(check)
            if check.raw is not None and check.status == "ok":
                row["visible"] = interpret("verify", check.raw)[0]
        results.append(row)
        print(plan, clip, index, first.status, "fresh", fresh, "replay", cached, flush=True)
    data = dict(arm=plan, grades=GRADES, records=results)
    path = PUBLIC / (plan + ".json")
    once(path, json.dumps(data, indent=2, allow_nan=False) + "\n")
    print(
        plan,
        digest(path),
        f"fresh={fresh} cached={cached} ms={(perf_counter_ns() - start) // 1_000_000} python_max_rss_kib={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}",
    )


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["verify"]:
        for p in PLANS:
            asyncio.run(run(p, online=False))
    elif len(sys.argv) == 3 and sys.argv[1] == "run":
        for p in PLANS:
            if p == sys.argv[2]:
                asyncio.run(run(p, online=True))
                break
        else:
            raise SystemExit("unknown development arm")
    else:
        raise SystemExit("use verify or run ARM")
