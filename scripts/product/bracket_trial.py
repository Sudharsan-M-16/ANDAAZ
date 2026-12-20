"""Paired temporal view study on development operations only."""

import asyncio
import hashlib
import json
import os
import resource
import subprocess
import sys
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from time import perf_counter, process_time

from scripts.rc2.media import DEV

from andaaz.inputs import digest
from andaaz.media import MAX_FRAME_BYTES
from andaaz.operations import Operation
from andaaz.proof import sha
from andaaz.scoring import error_ms
from andaaz.sequence import Pick
from andaaz.strands_local import CONTEXT, MAX_TOKENS

from . import bracket_policy as policy
from . import visibility_trial as prior
from .adapter import LARGE_MODEL, REVIEWED
from .events import Row, sample, write
from .grid import GRID, previous
from .grid_score import grades
from .navigation import check
from .ordering import read
from .sequence_inputs import operations, pair, plan
from .sequence_trial import LABELS, RESULT, outcome, validate
from .sheets import HEIGHT, WIDTH, pixels
from .vision import PUBLIC, config, key_for, one, safe

RULES = PUBLIC / "brackets-protocol.md"
LOCK = PUBLIC / "brackets-inputs.json"
# Receipts retain the pre-redaction study identity. Validate the portable copy separately.
ORIGINAL = "7f2d8a9c0525d9d9d177ad4df55f5d817c4b4ec67c613283233e6966bfe718aa"
CAPTURE = PUBLIC / "brackets-turns.json"
OUTPUT = PUBLIC / "brackets-scores.json"
VERSUS = ("word", "line", "model", "rerank")
type Trial = tuple[Operation, str, tuple[bytes, ...], str]
type Inputs = dict[str, list[Trial]]
type Pair = tuple[policy.Position, policy.Position]
RGB_SIZE = WIDTH * HEIGHT * 3
EMPTY = b"\x80" * RGB_SIZE


def montage(rows: Pair, frames: dict[int, bytes]) -> bytes:
    result = bytearray()
    for row in rows:
        cells = [frames[t] if t is not None else EMPTY for t in row]
        if len(cells) != 3 or any(len(cell) != RGB_SIZE for cell in cells):
            raise ValueError("wrong bracket shape")
        for start in range(0, RGB_SIZE, WIDTH * 3):
            for image in cells:
                result.extend(image[start : start + WIDTH * 3])
    return bytes(result)


def encode(rows: Pair, frames: dict[int, bytes]) -> bytes:
    image = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{WIDTH * 3}x{HEIGHT * 2}",
            "-i",
            "pipe:0",
            "-frames:v",
            "1",
            "-q:v",
            "5",
            "-c:v",
            "mjpeg",
            "-threads",
            "1",
            "-f",
            "image2pipe",
            "pipe:1",
        ],
        input=montage(rows, frames),
        capture_output=True,
        check=True,
        timeout=15,
    ).stdout
    if (
        not image.startswith(b"\xff\xd8")
        or not image.endswith(b"\xff\xd9")
        or len(image) > MAX_FRAME_BYTES
    ):
        raise ValueError("unusable bracket image")
    return image


def enrolled_frames(
    name: str, items: tuple[Operation, ...]
) -> tuple[dict[int, bytes], dict[int, str]]:
    grades(name)
    _, expected = previous(name)
    pairs = read(GRID)["recordings"][name]["cells"]
    for cell in pairs:
        expected[cell["ref"], cell["at"]] = cell["rgb_sha256"]
    ticks = sorted(
        {t for op in items for row in policy.positions(op) for t in row if t is not None}
    )
    frames: dict[int, bytes] = {}
    for k in range(0, len(ticks), 170):
        frames.update(pixels(name, ticks[k : k + 170]))
    hashes = {t: hashlib.sha256(data).hexdigest() for t, data in frames.items()}
    if any(hashes[t] != h for (_, t), h in expected.items() if t in hashes):
        raise ValueError("changed grid pixels")
    return frames, hashes


def enroll(*, freeze: bool) -> Inputs:
    check(prior.SCORE, "7c7fc0d9c2341625212b4ba8aaa87c2db20f9f1fdf1196fd8d81b33948b7363b")
    check(prior.OUTPUT, prior.CONTROLS)
    check(RESULT, prior.TURNS)
    manifest = validate()
    prepared: Inputs = {}
    schedule: Row = {}
    for name in DEV:
        items = operations(name)
        frames, hashes = enrolled_frames(name, items)
        prepared[name] = []
        cases: list[Row] = []
        for op, (old, text, original), retained in zip(
            items, plan(name, create=False), manifest["recordings"][name], strict=True
        ):
            if old != retained or old["word"] != op.event.word:
                raise ValueError("displaced source input")
            rows = policy.positions(op)
            pics: list[bytes] = []
            for idx in range(3):
                first, second = rows[2 * idx], rows[2 * idx + 1]
                if pair(frames[first[1]], frames[second[1]]) != original[idx]:
                    raise ValueError("center image mismatch")
                pics.append(encode((first, second), frames))
            images = tuple(pics)
            key = key_for(LARGE_MODEL, "brackets", text, images)
            prepared[name].append((op, text, images, key))
            cases.append(
                dict(
                    key=key,
                    word=op.event.word,
                    old=old["key"],
                    quote=sha(text),
                    rows=rows,
                    images=[hashlib.sha256(pic).hexdigest() for pic in pics],
                )
            )
        schedule[name] = dict(proxy=sample(name).proxy, rgb=hashes, cases=cases)
        print(name, len(cases), "actions", len(hashes), "distinct positions", flush=True)
    if len({key for group in prepared.values() for *_, key in group}) != 43:
        raise ValueError("all distinct development requests required")
    files = [
        RULES,
        prior.SCORE,
        LABELS,
        RESULT,
        GRID,
        Path(__file__).relative_to(Path.cwd()),
        Path(policy.__file__).relative_to(Path.cwd()),
    ]
    expected = dict(
        files={str(p): digest(p) for p in files},
        original_manifest=ORIGINAL,
        model=LARGE_MODEL,
        weights=REVIEWED[LARGE_MODEL],
        config=config("brackets"),
        recordings=schedule,
    )
    if freeze:
        write(LOCK, expected)
    encoded = json.dumps(expected, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n"
    check(LOCK, sha(encoded))
    return prepared


async def capture(prepared: Inputs, *, live: bool) -> Row:
    records: Row = {}
    calls = 0
    for name, group in prepared.items():
        rows: list[Row] = []
        for op, text, pics, key in group:
            r, hit = await one(LARGE_MODEL, "brackets", text, pics, online=live)
            if r.key != key:
                raise ValueError("displaced temporal response")
            votes = None
            if (
                r.status == "ok"
                and r.raw is not None
                and r.turn.input_tokens
                and r.turn.input_tokens + MAX_TOKENS < CONTEXT
            ):
                votes = policy.parse(r.raw).model_dump()
            calls += int(not hit)
            rows.append(dict(word=op.event.word, votes=votes, trace=safe(r)))
            print(
                name,
                len(rows),
                "cached" if hit else "new",
                r.status,
                r.turn.input_tokens,
                r.turn.elapsed_ms,
                "ms",
                flush=True,
            )
        records[name] = rows
    print("new calls", calls)
    write(CAPTURE, dict(enrollment=ORIGINAL, records=records))
    return records


def eligible(
    arm: policy.Arm,
    counts: Counter[str],
    controls: Mapping[str, Counter[str]],
    losses: Mapping[str, object],
) -> bool:
    base = controls["rerank"]
    return (
        arm != "extend"
        and not any(losses.values())
        and counts["joint"] > max(controls[b]["joint"] for b in VERSUS)
        and counts["relevant"] * base["selected"] > base["relevant"] * counts["selected"]
        and counts["hidden_abstained"] >= base["hidden_abstained"]
        and counts["near"] >= base["near"]
        and not any(
            counts[k] for k in ("failed", "invalid_reference", "extra_selected", "ungraded")
        )
    )


def relevance(
    at: int,
    centers: tuple[int, ...],
    line: str,
    j: int,
    grid: dict[tuple[int, int], bool],
    exact: bool,
) -> bool | None:
    label = grid.get((j, at))
    if exact and label is None:
        raise ValueError("missing within-interval grade")
    if at not in centers:
        return label
    original = line.split()[centers.index(at)].endswith("+")
    if label is not None and label != original:
        raise ValueError("disagreement on original frame")
    return original


def score(prepared: Inputs, records: Row) -> None:
    old = read(RESULT)["records"]
    controls = read(prior.SCORE)
    labels = read(LABELS)["recordings"]
    totals: dict[policy.Arm, Counter[str]] = {arm: Counter[str]() for arm in policy.ARMS}
    reports: Row = {}
    for name, group in prepared.items():
        data = sample(name)
        all_cells = grades(name)
        counts = {arm: Counter[str]() for arm in policy.ARMS}
        cases: list[Row] = []
        base = controls["recordings"][name]
        for (op, _, _, key), trace, prior_turn, control, line in zip(
            group, records[name], old[name], base["cases"], labels[name], strict=True
        ):
            if not (
                op.event.word == trace["word"] == prior_turn["word"] == control["word"]
                and trace["trace"]["key"] == key
            ):
                raise ValueError("unpaired bracket response")
            previous_pick = (
                Pick.model_validate(prior_turn["answer"]) if prior_turn["answer"] else None
            )
            j: int | None = control["reference"]
            ref = data.refs[j] if j is not None else None
            visible = bool(ref and ref.targets)
            comparisons = {arm: control["scores"][arm] for arm in VERSUS}
            if comparisons["model"]["at"] != (previous_pick.time(op) if previous_pick else None):
                raise ValueError("displaced sequence output")
            votes = policy.Verdict.model_validate(trace["votes"]) if trace["votes"] else None
            for arm in policy.ARMS:
                chosen = policy.select(op, votes, previous_pick, arm)
                pick = Pick(cell=chosen.slot, feature="unknown") if chosen else None
                at = chosen.at if chosen else None
                distance = error_ms(at, ref) if at is not None and ref and ref.targets else None
                grade: bool | None = False
                if j is not None and visible and at is not None:
                    grade = relevance(at, op.window.times, line, j, all_cells, distance == 0)
                metrics = outcome(
                    pick,
                    at=at,
                    visible=visible,
                    matched=ref is not None,
                    distance=distance,
                    relevant=bool(grade),
                    supported=False,
                )
                metrics["ungraded"] = int(grade is None)
                metrics["invalid_reference"] += int(
                    votes is not None
                    and chosen is None
                    and (arm != "context" or previous_pick is not None)
                )
                metrics["side"] = int(at is not None and pick is not None and pick.time(op) != at)
                counts[arm].update(metrics)
                totals[arm].update(metrics)
                comparisons[arm] = dict(
                    at=at,
                    slot=chosen.slot if chosen else None,
                    distance=distance,
                    **{k: v for k, v in metrics.items() if v},
                )
            cases.append(dict(word=op.event.word, reference=j, scores=comparisons))
        reports[name] = dict(
            cases=cases, counts={**{k: base["counts"][k] for k in VERSUS}, **counts}
        )
    effects: Row = {}
    for arm, metrics in totals.items():
        gains: Row = {k: [] for k in VERSUS}
        losses: Row = {k: [] for k in VERSUS}
        for recording, report in reports.items():
            for case in report["cases"]:
                scores = case["scores"]
                for baseline in VERSUS:
                    if bool(scores[arm].get("joint")) != bool(scores[baseline].get("joint")):
                        changes = gains if scores[arm].get("joint") else losses
                        changes[baseline].append([recording, case["reference"]])
        keep = eligible(arm, metrics, controls["totals"], losses)
        effects[arm] = dict(gains=gains, losses=losses, eligible=keep)
        print(arm, dict(metrics), "eligible", keep)
    write(
        OUTPUT,
        dict(
            enrollment=ORIGINAL,
            turns=digest(CAPTURE),
            origin="provisional-ai",
            recordings=reports,
            totals={**{k: controls["totals"][k] for k in VERSUS}, **totals},
            effects=effects,
        ),
    )


def main(action: str) -> None:
    if action not in ("freeze", "run", "replay"):
        raise ValueError("wrong action")
    os.umask(0o077)
    start, cpu = perf_counter(), process_time()
    prepared = enroll(freeze=action == "freeze")
    if action != "freeze":
        records = asyncio.run(capture(prepared, live=action == "run"))
        score(prepared, records)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(
        "wall s",
        round(perf_counter() - start, 3),
        "CPU s",
        round(process_time() - cpu, 3),
        "child CPU s",
        round(child.ru_utime + child.ru_stime, 3),
        "peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        child.ru_maxrss,
    )


if __name__ == "__main__":
    main(sys.argv[1])
