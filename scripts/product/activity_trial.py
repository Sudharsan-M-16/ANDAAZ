"""Compare actual individually addressed activity images, with no access to labels in a turn."""

import asyncio
import hashlib
import json
import logging
import os
import resource
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter_ns, process_time

from pydantic import Field
from scripts import local_choice
from scripts.local_choice import CONTEXT
from scripts.rc2.media import DEV

from andaaz.cache import fingerprint
from andaaz.claims import inspect_choice
from andaaz.contracts import Digest, Record
from andaaz.inputs import digest
from andaaz.operations import Operation
from andaaz.privacy import private_directory
from andaaz.scoring import error_ms
from andaaz.selection import Failure, Fault, Request
from andaaz.sequence import SLOTS, Pick
from andaaz.session import checked_bytes, checked_file, save_new
from andaaz.stills import split_jpegs
from andaaz.v1_cards import Violation

from . import visibility_trial as prior
from .bracket_policy import NONVISUAL
from .bracket_trial import VERSUS, relevance
from .events import Row, sample, write
from .grid import GRID, previous
from .grid_score import grades
from .motion_study import SCHEDULE
from .navigation import check
from .ordering import read
from .sequence_inputs import operations, plan
from .sequence_trial import LABELS, outcome, validate
from .sheets import HEIGHT, WIDTH, pixels
from .vision import PUBLIC

STORE = Path("artifacts/ultimate/activity")
RULES = PUBLIC / "activity-protocol.md"
ARCHIVE = PUBLIC / "activity-inputs.json"
ARCHIVE_DIGEST = "93a03a1774d84d9c801c5fa34736c754f706f64ed8b398127ca18e2e96df5e43"
ORIGINAL = "da8f44561ad11c9bcedbb2e4498e178e58846a91d30649214b6307a3f3b52e29"
LOCK = PUBLIC / "activity-context-inputs.json"
CAPTURE = PUBLIC / "activity-context-turns.json"
OUTPUT = PUBLIC / "activity-context-scores.json"
MOTION = "f82441ebbf2ea597bd7a43567aa68491bd0ec1df01638757df8e0c33ebdc7435"
RERANK = "7c7fc0d9c2341625212b4ba8aaa87c2db20f9f1fdf1196fd8d81b33948b7363b"
ARMS = ("direct", "agreement", "extend")


@dataclass(frozen=True)
class Trial:
    op: Operation
    times: tuple[int, ...]
    request: Request
    key: str


class Turn(Record):
    key: Digest
    raw: str | None = Field(max_length=4096)
    sha256: Digest | None
    error: Failure | None
    milliseconds: int = Field(ge=0)
    input_tokens: int | None = Field(ge=0)
    output_tokens: int | None = Field(ge=0)


def proposal(op: Operation, text: str, times: tuple[int, ...], images: tuple[bytes, ...]) -> Trial:
    w = op.window
    if (
        len(images) != 6
        or len(times) != 6
        or tuple(sorted(set(times))) != times
        or not all(w.start_ms <= t < w.stop_ms for t in times)
        or not all(images)
    ):
        raise ValueError("unexpected activity times")
    labels = tuple(f"c01-f{i:02d}" for i in range(1, 7))
    quote = json.loads(text)
    if set(quote) != {"before", "marked", "after"} or quote["marked"] != op.event.term:
        raise ValueError("wrong action")
    body = json.dumps(
        dict(
            cue_id="c01",
            quote=quote,
            start_ms=op.event.at_ms,
            end_ms=op.event.end_ms,
            views=list(zip(labels, times, strict=True)),
        ),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    if len(body.encode()) > 4096:
        raise ValueError("overlong context")
    request = Request(body, labels, images, None)
    return Trial(
        op, times, request, fingerprint("activity", asdict(local_choice.route()), request.key)
    )


def answer(case: Trial, raw: str) -> tuple[int | None, tuple[Violation, ...], bool]:
    views = dict(zip(case.request.labels, case.times, strict=True))
    window = case.op.window
    reply, errors = inspect_choice("c01", views, window.start_ms, window.stop_ms, raw.encode())
    if not reply or reply.selected_frame_id is None:
        return None, errors, False
    return views[reply.selected_frame_id], (), reply.visibility == "CLEAR"


def choose(
    case: Trial, at: int | None, failed: bool, old: int | None, clear: bool = False
) -> dict[str, int | None]:
    if (at is not None and at not in case.times) or (
        old is not None and old not in case.op.window.times
    ):
        raise ValueError("foreign timestamp")
    if (
        failed
        or case.op.scope in ("non_use", "completed")
        or case.op.event.term.casefold() in NONVISUAL
    ):
        return dict.fromkeys(ARMS)
    return dict(
        direct=at,
        agreement=old if old is not None and at is not None and abs(old - at) <= 500 else None,
        extend=old if old is not None else at if clear else None,
    )


def eligible(counts: Counter[str], controls: Row, losses: Row) -> bool:
    if any(counts[k] for k in ("failed", "invalid_reference", "extra_selected", "ungraded")):
        return False
    base = controls["rerank"]
    return (
        not any(losses.values())
        and counts["joint"] > max(controls[k]["joint"] for k in VERSUS)
        and counts["relevant"] * base["selected"] > base["relevant"] * counts["selected"]
        and counts["hidden_abstained"] >= base["hidden_abstained"]
        and counts["near"] >= base["near"]
    )


def encoded(name: str, ticks: list[int]) -> tuple[dict[int, str], dict[int, bytes]]:
    grades(name)
    _, expected = previous(name)
    for cell in read(GRID)["recordings"][name]["cells"]:
        expected[cell["ref"], cell["at"]] = cell["rgb_sha256"]
    frames = pixels(name, ticks)
    rgb = {t: hashlib.sha256(frames[t]).hexdigest() for t in ticks}
    if any(rgb[t] != h for (_, t), h in expected.items() if t in rgb):
        raise ValueError("changed graded pixels")
    raw = subprocess.run(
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
            f"{WIDTH}x{HEIGHT}",
            "-i",
            "pipe:0",
            "-threads",
            "1",
            "-q:v",
            "2",
            "-flags",
            "+bitexact",
            "-c:v",
            "mjpeg",
            "-f",
            "image2pipe",
            "pipe:1",
        ],
        input=b"".join(frames[t] for t in ticks),
        check=True,
        capture_output=True,
        timeout=30,
    )
    return rgb, split_jpegs(raw.stdout, tuple(ticks), (WIDTH, HEIGHT))


def check_original(prepared: dict[str, list[Trial]], recordings: Row) -> None:
    """Rebind the original failed turns without authorizing further use of that configuration."""
    check(ARCHIVE, ARCHIVE_DIGEST)
    archive = read(ARCHIVE)
    capture = PUBLIC / "activity-turns.json"
    check(capture, "9b5cb1dac0fec05e9f2a6bdcedf935827bf2eb7b656cfa22403eef765dfa9442")
    check(
        PUBLIC / "activity-scores.json",
        "9669ad0c8e7f12fa6d8d8a6603a0716dfedb10fc4269fbf4f8905cc6f82c22bb",
    )
    records = read(capture)
    if records["registration"] != ORIGINAL or archive["route"] == asdict(local_choice.route()):
        raise ValueError("unexpected previous configuration")
    observed = 0
    for name, group in prepared.items():
        old = archive["recordings"][name]
        now = recordings[name]
        if old["proxy"] != now["proxy"] or old["rgb"] != now["rgb"]:
            raise ValueError("different image inputs")
        for trial, first, again, receipt in zip(
            group, old["cases"], now["cases"], records["records"][name], strict=True
        ):
            key = fingerprint("activity", archive["route"], trial.request.key)
            if (
                first != {**again, "key": key}
                or key == trial.key
                or first["word"] != receipt["word"]
            ):
                raise ValueError("changed trial material")
            previous = retained_turn(key)
            if (
                previous.error != "ERROR"
                or previous.model_dump(exclude={"raw"}) != receipt["trace"]
            ):
                raise ValueError("unexpected prior outcome")
            observed += 1
    print("Verified", observed, "earlier failed turns, original images and input digests")
    if observed != 43:
        raise ValueError("wrong prior count")


def enroll(*, freeze: bool, archive_only: bool = False) -> dict[str, list[Trial]]:
    check(SCHEDULE, MOTION)
    check(prior.SCORE, RERANK)
    check(LABELS, prior.GRADE)
    manifest = validate()
    recordings: Row = {}
    prepared: dict[str, list[Trial]] = {}
    for name in DEV:
        source = sample(name)
        scheduled = read(SCHEDULE)["recordings"][name]
        if scheduled["proxy"] != source.proxy:
            raise ValueError("wrong recording")
        schedule = scheduled["rows"]
        times = [tuple(r["arms"]["activity"]["times"]) for r in schedule]
        ticks = sorted({t for ts in times for t in ts})
        rgb, images = encoded(name, ticks)
        rows: list[Row] = []
        prepared[name] = []
        for op, (original, text, _), old, r, ts in zip(
            operations(name),
            plan(name, create=False),
            manifest["recordings"][name],
            schedule,
            times,
            strict=True,
        ):
            if (
                old != original
                or op.event.word != r["word"]
                or original["times"] != r["arms"]["adaptive"]["times"]
            ):
                raise ValueError("displaced case")
            case = proposal(op, text, ts, tuple(images[t] for t in ts))
            prepared[name].append(case)
            rows.append(
                dict(
                    key=case.key,
                    previous=old["key"],
                    word=r["word"],
                    times=list(ts),
                    jpeg=[hashlib.sha256(p).hexdigest() for p in case.request.images],
                )
            )
        recordings[name] = dict(
            proxy=source.proxy, rgb={str(t): h for t, h in rgb.items()}, cases=rows
        )
        print(name, len(rows), "actions", len(ticks), "positions")
    if (
        sum(map(len, prepared.values())) != 43
        or len({t.key for group in prepared.values() for t in group}) != 43
    ):
        raise ValueError("incomplete registration")
    check_original(prepared, recordings)
    if archive_only:
        return prepared
    files = [
        RULES,
        PUBLIC / "activity-context-protocol.md",
        ARCHIVE,
        Path("scripts/product/bracket_policy.py"),
        Path("scripts/product/bracket_trial.py"),
        SCHEDULE,
        prior.SCORE,
        LABELS,
        GRID,
        Path(__file__).relative_to(Path.cwd()),
        Path(local_choice.__file__).relative_to(Path.cwd()),
        Path("src/andaaz/claims.py"),
        Path("src/andaaz/selection.py"),
    ]
    expected = dict(
        files={str(p): digest(p) for p in files},
        route=asdict(local_choice.route()),
        recordings=recordings,
    )
    if freeze:
        write(LOCK, expected)
    if LOCK.is_symlink() or read(LOCK) != expected:
        raise ValueError("wrong activity registration")
    print("Registered", digest(LOCK))
    return prepared


async def read_turn(candidate: Trial, *, live: bool) -> tuple[Turn, bool]:
    key = candidate.key
    if (
        proposal(
            candidate.op,
            json.dumps(json.loads(candidate.request.text)["quote"]),
            candidate.times,
            candidate.request.images,
        )
        != candidate
    ):
        raise ValueError("input identity mismatch")
    path = STORE / (key + ".json")
    marker = STORE / ("reserved-" + key)
    if marker.is_symlink() or path.is_symlink():
        raise ValueError("unsafe receipt")
    with private_directory(STORE, create=live):
        cached = path.exists()
        if not cached:
            if not live or marker.exists():
                raise ValueError("missing or interrupted request")
            save_new(STORE, marker.name, key.encode())
            begin = perf_counter_ns()
            raw = None
            error: Failure | None = None
            response = None
            try:
                async with asyncio.timeout(75):
                    response = await local_choice.dispatch(candidate.request)
                raw = response.raw.decode()
            except TimeoutError:
                error = "TIMEOUT"
            except Fault as exc:
                error = exc.code
            except (OSError, ValueError):
                error = "ERROR"
            turn = Turn(
                key=key,
                raw=raw,
                sha256=hashlib.sha256(raw.encode()).hexdigest() if raw is not None else None,
                error=error,
                milliseconds=(perf_counter_ns() - begin) // 1_000_000,
                input_tokens=response.tokens_in if response else None,
                output_tokens=response.tokens_out if response else None,
            )
            save_new(STORE, path.name, turn.model_dump_json().encode())
        return retained_turn(key), cached


def retained_turn(key: str) -> Turn:
    path = STORE / (key + ".json")
    marker = STORE / ("reserved-" + key)
    buf = checked_file(path, 32768)
    retained = Turn.model_validate_json(buf)
    if (
        retained.key != key
        or buf != retained.model_dump_json().encode()
        or checked_bytes(marker, 64) != key.encode()
        or (retained.error is None) != (retained.raw is not None)
        or (
            retained.sha256
            != (
                hashlib.sha256(retained.raw.encode()).hexdigest()
                if retained.raw is not None
                else None
            )
        )
    ):
        raise ValueError("wrong activity receipt")
    return retained


async def capture(prepared: dict[str, list[Trial]], *, live: bool) -> Row:
    results: Row = {}
    first = perf_counter_ns()
    cpu = process_time()
    for name, group in prepared.items():
        rows: list[Row] = []
        for i, case in enumerate(group, 1):
            turn, cached = await read_turn(case, live=live)
            at, errors, clear = (
                answer(case, turn.raw) if turn.raw is not None else (None, (), False)
            )
            invalid = bool(
                errors
                or turn.error
                or turn.input_tokens is None
                or turn.output_tokens is None
                or turn.input_tokens + turn.output_tokens >= CONTEXT
            )
            rows.append(
                dict(
                    word=case.op.event.word,
                    at=at if not invalid else None,
                    clear=clear and not invalid,
                    failed=invalid,
                    codes=list(errors),
                    trace=turn.model_dump(exclude={"raw"}),
                )
            )
            print(
                name,
                i,
                "cached" if cached else "new",
                turn.error or ("invalid" if invalid else "ok"),
                turn.milliseconds,
                "ms",
                flush=True,
            )
            if live and turn.error is not None:
                raise ValueError("interrupted, no further work authorized")
        results[name] = rows
    print(
        "wall s",
        round((perf_counter_ns() - first) / 1e9, 3),
        "CPU seconds",
        round(process_time() - cpu, 3),
        "client peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    write(CAPTURE, dict(registration=digest(LOCK), records=results))
    return results


def score(prepared: dict[str, list[Trial]], predictions: Row) -> None:
    control = read(prior.SCORE)
    labels = read(LABELS)["recordings"]
    reports: Row = {}
    totals = {arm: Counter[str]() for arm in ARMS}
    for name, group in prepared.items():
        source = sample(name)
        known = grades(name)
        baseline = control["recordings"][name]
        counts = {arm: Counter[str]() for arm in ARMS}
        cases: list[Row] = []
        for trial, row, old, line in zip(
            group, predictions[name], baseline["cases"], labels[name], strict=True
        ):
            if trial.key != row["trace"]["key"] or not (
                trial.op.event.word == row["word"] == old["word"]
            ):
                raise ValueError("unpaired decision")
            j: int | None = old["reference"]
            ref = source.refs[j] if j is not None else None
            visible = bool(ref and ref.targets)
            results = {b: old["scores"][b] for b in VERSUS}
            choices = choose(trial, row["at"], row["failed"], results["rerank"]["at"], row["clear"])
            for arm, at in choices.items():
                distance = error_ms(at, ref) if at is not None and ref and ref.targets else None
                grade: bool | None = False
                if at is not None and j is not None and visible:
                    grade = relevance(at, trial.op.window.times, line, j, known, distance == 0)
                slots = trial.times if at in trial.times else trial.op.window.times
                pick = (
                    None
                    if row["failed"]
                    else Pick(
                        cell=SLOTS[slots.index(at)] if at is not None else "none", feature="unknown"
                    )
                )
                values = outcome(
                    pick,
                    at=at,
                    visible=visible,
                    matched=j is not None,
                    distance=distance,
                    relevant=bool(grade),
                    supported=False,
                )
                values["ungraded"] = int(grade is None)
                values["invalid_reference"] += int(bool(set(row["codes"]) & {"V02", "V03", "V04"}))
                counts[arm].update(values)
                totals[arm].update(values)
                results[arm] = dict(
                    at=at, distance=distance, **{k: v for k, v in values.items() if v}
                )
            cases.append(dict(word=row["word"], reference=j, scores=results))
        reports[name] = dict(cases=cases, counts=counts)
    effects: Row = {}
    for arm, metrics in totals.items():
        if tuple(metrics[k] for k in ("proposed", "visible", "hidden", "extra")) != (43, 31, 10, 2):
            raise ValueError("denominator drift")
        gains: Row = {b: [] for b in VERSUS}
        losses: Row = {b: [] for b in VERSUS}
        for name, report in reports.items():
            for case in report["cases"]:
                result = case["scores"]
                for b in VERSUS:
                    if bool(result[arm].get("joint")) != bool(result[b].get("joint")):
                        (gains if result[arm].get("joint") else losses)[b].append(
                            [name, case["reference"]]
                        )
        decision = eligible(metrics, control["totals"], losses)
        effects[arm] = dict(eligible=decision, gains=gains, losses=losses)
        print(arm, dict(metrics), "eligible", decision)
    write(
        OUTPUT,
        dict(
            registration=digest(LOCK),
            turns=digest(CAPTURE),
            origin="provisional-ai",
            recordings=reports,
            totals={**{b: control["totals"][b] for b in VERSUS}, **totals},
            effects=effects,
        ),
    )


def main(action: str) -> None:
    if action == "archived":
        enroll(freeze=False, archive_only=True)
        return
    if action not in ("freeze", "run", "replay"):
        raise ValueError("unsupported operation")
    inputs = enroll(freeze=action == "freeze")
    if action != "freeze":
        results = asyncio.run(capture(inputs, live=action == "run"))
        score(inputs, results)


if __name__ == "__main__":
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    main(sys.argv[1] if len(sys.argv) == 2 else "")
