"""Development-only challenge of the original three sampling positions. No holdout access."""

import asyncio
import hashlib
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from scripts.rc2.media import BASE, DEV, fixed, once
from scripts.rc2.profile import recording
from scripts.rc2.trial import trial_requests

from andaaz.inputs import digest
from andaaz.media import VIDEO, decoded_times, frame_path, read_image, transcode
from andaaz.proof import sha
from andaaz.scene import WORDING, Choice
from andaaz.strands_local import MODEL

from .score import pool, review
from .speech import Span, sample
from .vision import DOCS, PUBLIC, interpret, one, safe

FOLDER = Path("artifacts/product/wide")
PLAN = PUBLIC / "window.json"
Row = dict[str, Any]


def gather(*, prepare: bool) -> list[tuple[Row, str, tuple[bytes, ...]]]:
    table = json.loads((PUBLIC / "retrieval.json").read_bytes())
    inputs: list[tuple[Row, str, tuple[bytes, ...]]] = []
    for name in DEV:
        src = BASE / name / VIDEO
        if src.is_symlink() or digest(src) != fixed(name).identity.video:
            raise ValueError("wrong development proxy")
        ticks = sorted(t for t in decoded_times(src, recording(name).length_ms) if t % 125 == 0)
        clock = dict.fromkeys(ticks, 0)
        folder = FOLDER / name
        if prepare:
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        positions = table["recordings"][name]["protected_wide"]["candidates"]
        for i, (request, times) in enumerate(zip(trial_requests(name), positions, strict=True)):
            line = request.line
            if tuple(times) != sample(
                Span(line.start_ms, line.end_ms, ""), clock, 3, wide=True, adaptive=False
            ):
                raise ValueError("grid mismatch")
            images: list[bytes] = []
            frames: list[Row] = []
            for t in times:
                path = frame_path(folder, t)
                if any(p.is_symlink() for p in (path, *path.parents)):
                    raise ValueError("unexpected link")
                if prepare and not path.exists():
                    with TemporaryDirectory(dir=folder) as tmp:
                        photo = Path(tmp) / "shot.jpg"
                        transcode(
                            src,
                            photo,
                            t,
                            "-frames:v",
                            "1",
                            "-vf",
                            "scale=480:270:flags=lanczos",
                            "-q:v",
                            "3",
                        )
                        with path.open("xb") as out:
                            out.write(read_image(photo))
                jpeg = read_image(path)
                images.append(jpeg)
                frames.append(dict(at=t, sha256=hashlib.sha256(jpeg).hexdigest()))
            inputs.append(
                (
                    dict(clip=name, index=i, quote_sha256=sha(line.text), frames=frames),
                    line.text,
                    tuple(images),
                )
            )
    if len(inputs) != 17:
        raise ValueError("missing development inputs")
    return inputs


async def run(*, online: bool) -> None:
    if digest(PLAN) != PLAN_DIGEST:
        raise ValueError("pregrades changed")
    rows = json.loads(PLAN.read_bytes())["rows"]
    old = json.loads((DOCS / "trial-results.json").read_bytes())
    results: list[Row] = []
    proposed: list[Row] = []
    checked: list[Row] = []
    nearest: list[Row] = []
    fresh = cached = 0
    for (request, text, images), g in zip(gather(prepare=False), rows, strict=True):
        name = g["clip"]
        index = g["index"]
        if request != {**g, "frames": [dict(at=f["at"], sha256=f["sha256"]) for f in g["frames"]]}:
            raise ValueError("changed request")
        first, reused = await one(MODEL, "property", text, images, online=online)
        fresh += int(not reused)
        cached += int(reused)
        frame, mark = (
            interpret("property", first.raw)
            if first.status == "ok" and first.raw
            else ("unavailable", None)
        )
        item: Row = dict(
            clip=name,
            index=index,
            selection=safe(first),
            answer=frame,
            feature=mark,
            review=None,
            visible=None,
        )
        if mark not in (None, "uncertain"):
            q = Choice.model_validate(dict(frame=frame, feature=mark))
            check, reused = await one(
                MODEL, "verify", WORDING[q.feature], (images["ABC".index(q.frame)],), online=online
            )
            fresh += int(not reused)
            cached += int(reused)
            item["review"] = safe(check)
            if check.status == "ok" and check.raw:
                item["visible"] = interpret("verify", check.raw)[0]
        results.append(item)
        times = [f["at"] for f in g["frames"]]
        case = next(r for r in old[name]["cases"] if r["prediction"] == index)
        case["candidates_ms"] = times
        mid = sum(case["asr_ms"])
        candidate = min(range(3), key=lambda j: (abs(2 * times[j] - mid), times[j]))
        nearest.append(
            review(
                case, dict(answer="ABC"[candidate], feature=None), g, classic=False, second=False
            )
        )
        proposed.append(review(case, item, g, classic=False, second=False))
        checked.append(review(case, item, g, classic=False, second=True))
        print(name, index, first.status, "fresh", fresh, "cached", cached, flush=True)
    result: Row = dict(
        pregrades=PLAN_DIGEST,
        records=results,
        nearest=pool(nearest),
        proposed=pool(proposed),
        checked=pool(checked),
    )
    for key in ("nearest", "proposed", "checked"):
        print(key, result[key]["totals"])
    once(PUBLIC / "window-results.json", json.dumps(result, indent=2, allow_nan=False) + "\n")


PLAN_DIGEST = "4168bc3690efbc85b8b49807c5e4eb62d83438ab3322de293198444b74feccc1"


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["prepare"]:
        source = gather(prepare=True)
        once(FOLDER / "inputs.json", json.dumps([r for r, _, _ in source], indent=2) + "\n")
        print("Matched development inputs", len(source), digest(FOLDER / "inputs.json"))
    elif sys.argv[1:] in (["run"], ["verify"]):
        asyncio.run(run(online=sys.argv[1] == "run"))
    else:
        raise SystemExit("use prepare, run or verify")
