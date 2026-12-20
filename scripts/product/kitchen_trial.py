"""Registered CPU sound trial. All results are private until reduced to scores and digests."""

import csv
import json
import os
import resource
import sys
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from typing import Annotated, Literal, NamedTuple

import numpy as np
from pydantic import Field

from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Record
from andaaz.inputs import digest
from andaaz.session import checked_bytes, checked_file, lock_job, private_directory, save_new
from andaaz.sound import (
    RATE,
    RUNTIME,
    SPAN,
    STEP,
    YAMNET,
    Session,
    Tensor,
    open_model,
    window_count,
)
from andaaz.subprocesses import bounded

from . import kitchen_events as metric
from . import kitchen_set as cohort
from . import soundbank as source
from .acoustic_assets import LABELS, MODEL, ROOT, assets
from .events import Row, write
from .navigation import check

PUBLIC = Path("docs/evaluation/product")
RULES = PUBLIC / "kitchen-protocol.md"
LOCK = PUBLIC / "kitchen-lock.json"
REPORT = PUBLIC / "kitchen-scores.json"
CACHE = source.BASE / "timed"
COLS = (361, 358, 363, 364, 359, 484, 282, 365, 354, 432)
SCALE = 1_000_000
SAMPLES = RATE * 10
BLOCK = RATE * 12
COLUMNS = 1024 + len(COLS)
OBS = metric.CELLS * COLUMNS + 20 * 4
DENSE = tuple((i % 3 + 1) * 25 + 1 + i // 3 for i in range(metric.CELLS))
DELAYS = (0, 14200, 11640, 9080)
WAV = bytes.fromhex(
    "52494646c4ea1a0057415645666d7420100000000100010044ac000010b102000400200064617461a0ea1a00"
)


class Turn(Record):
    key: Digest
    payload: Digest | None
    raw: tuple[Digest, Digest] | None
    elapsed_us: Annotated[int, Field(gt=0)]
    error: Literal["RECOGNITION_FAILED"] | None


class Features(NamedTuple):
    direct: metric.Matrix
    dense: metric.Matrix
    design: metric.Matrix


def configuration() -> Row:
    if version("onnxruntime") != RUNTIME or (SPAN, STEP) != (15600, 7680):
        raise ValueError("changed sound frontend")
    assets(model=True, download=False)
    with (ROOT / LABELS).open(encoding="utf-8") as labels:
        values = list(csv.reader(labels))[1:]
    if len(values) != 521 or [int(values[j][0]) for j in COLS] != list(COLS):
        raise ValueError("wrong class map")
    ffmpeg, _ = bounded(["ffmpeg", "-version"], timeout=5, output_limit=16384)
    return dict(
        plan=digest(RULES),
        index=digest(cohort.INDEX),
        model=YAMNET,
        labels=digest(ROOT / LABELS),
        runtime=RUNTIME,
        numpy=np.__version__,
        ffmpeg=source.sha(ffmpeg),
        columns=COLS,
        delays=DELAYS,
        frames=DENSE,
        code={
            str(p): digest(p)
            for p in [
                Path("src/andaaz/sound.py"),
                *(
                    Path("scripts/product") / f"{name}.py"
                    for name in ("kitchen_set", "soundbank", "kitchen_events", "kitchen_trial")
                ),
            ]
        },
    )


def audio(row: Row) -> bytes:
    path = source.BASE / (row["code"] + ".wav")
    data = checked_bytes(path, 1764044)
    if source.sha(data) != row["audio"] or data[:44] != WAV or len(data) != 1764044:
        raise ValueError("wrong sound input")
    output, _ = bounded(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "1",
            "-protocol_whitelist",
            "file",
            "-f",
            "wav",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "s16le",
            "pipe:1",
        ],
        timeout=10,
        output_limit=SAMPLES * 2,
    )
    if len(output) != 2 * SAMPLES or digest(path) != row["audio"]:
        raise ValueError("sound clock changed")
    return output


def layout(pcm: bytes) -> Tensor:
    if len(pcm) != 2 * SAMPLES:
        raise ValueError("ten seconds required")
    x = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / np.float32(32768)
    waveform = np.zeros(4 * BLOCK, dtype=np.float32)
    for i, delay in enumerate(DELAYS):
        start = i * BLOCK + delay
        waveform[start : start + SAMPLES] = x
    return waveform


def analyze(model: Session, pcm: bytes) -> tuple[bytes, tuple[str, str]]:
    signal = layout(pcm)
    scores, hidden = model.run(["output_0", "output_1"], {"waveform": signal})
    n = window_count(len(signal))
    if (
        scores.shape != (n, 521)
        or hidden.shape != (n, 1024)
        or any(x.dtype != np.float32 or not np.isfinite(x).all() for x in (scores, hidden))
        or scores.min() < 0
        or scores.max() > 1
        or hidden.min() < 0
    ):
        raise ValueError("invalid feature matrix")
    h = hidden[list(DENSE)].astype(np.float64)
    norm = np.linalg.norm(h, axis=1, keepdims=True)
    if not (norm > 0).all():
        raise ValueError("missing sound features")
    data = np.concatenate(
        [scores[:20, COLS[:4]].ravel(), scores[list(DENSE)][:, COLS].ravel(), (h / norm).ravel()]
    )
    raw = np.rint(data * SCALE).astype("<i4").tobytes()
    return raw, (source.sha(scores.tobytes()), source.sha(hidden.tobytes()))


def restored(raw: bytes) -> Features:
    if len(raw) != 4 * OBS:
        raise ValueError("wrong feature size")
    v = np.frombuffer(raw, dtype="<i4").astype(np.float64) / SCALE
    if v.min() < 0 or v.max() > 1:
        raise ValueError("invalid score")
    head = metric.CELLS * len(COLS) + 80
    direct = v[:80].reshape(20, 4)
    dense = v[80:head].reshape(metric.CELLS, len(COLS))
    unit = v[head:].reshape(metric.CELLS, 1024)
    if np.max(np.abs(np.linalg.norm(unit, axis=1) - 1)) > 2e-5:
        raise ValueError("invalid representation")
    return Features(direct, dense[:, :4], np.column_stack((unit, dense, np.ones(metric.CELLS))))


def recall(folder: Path, key: str) -> tuple[Turn, Features | None] | None:
    paths = {p.name for p in folder.glob(key + ".*")}
    if not paths:
        return None
    if checked_bytes(folder / (key + ".reserved"), 64) != key.encode():
        raise ValueError("incorrect reservation")
    turn = Turn.model_validate_json(checked_file(folder / (key + ".json"), 4096))
    if turn.key != key:
        raise ValueError("wrong computation")
    expected = {key + ".json", key + ".reserved"}
    if turn.error:
        if turn.raw or turn.payload or paths != expected:
            raise ValueError("bad error receipt")
        return turn, None
    if not turn.raw or paths != expected | {key + ".bin"}:
        raise ValueError("incomplete response")
    raw = checked_bytes(folder / (key + ".bin"), 4 * OBS)
    if source.sha(raw) != turn.payload:
        raise ValueError("damaged response")
    return turn, restored(raw)


def observe(folder: Path, key: str, model: Session, pcm: bytes) -> None:
    save_new(folder, key + ".reserved", key.encode())
    start = perf_counter_ns()
    try:
        raw, hashes = analyze(model, pcm)
        restored(raw)
    except (ValueError, RuntimeError, ArithmeticError):
        turn = Turn(
            key=key,
            payload=None,
            raw=None,
            elapsed_us=max(1, (perf_counter_ns() - start) // 1000),
            error="RECOGNITION_FAILED",
        )
    else:
        elapsed = max(1, (perf_counter_ns() - start) // 1000)
        save_new(folder, key + ".bin", raw)
        turn = Turn(key=key, payload=source.sha(raw), raw=hashes, elapsed_us=elapsed, error=None)
    save_new(folder, key + ".json", turn.model_dump_json().encode())


def evaluate(rows: tuple[cohort.Mixture, ...], good: dict[str, Features]) -> Row:
    design = {k: f.design for k, f in good.items()}
    methods: dict[str, dict[str, tuple[source.Event, ...]]] = {key: {} for key in metric.METHODS}
    training: dict[str, list[str]] = {}
    for row in rows:
        code = row.code
        if code not in good:
            for policy in methods.values():
                policy[code] = ()
            continue
        f = good[code]
        learned, training[code] = metric.scores(row, rows, design)
        methods["direct"][code] = metric.proposals(f.direct, dense=False)
        methods["dense"][code] = metric.proposals(f.dense, dense=True)
        methods["learned"][code] = metric.proposals(learned, dense=True)
        methods["union"][code] = metric.proposals(np.maximum(f.dense, learned), dense=True)
    results: Row = {}
    for criterion in ("iou", "collar"):
        results[criterion] = {
            policy: metric.tally(rows, predictions, criterion, methods["direct"])
            for policy, predictions in methods.items()
        }
        for name, report in results[criterion].items():
            print(
                criterion,
                name,
                report["summary"],
                "absent alarms",
                report["false_alarms"],
                "new",
                report["new_alarms"],
            )
    return dict(training=training, proposals=methods, results=results)


def run(mode: str) -> None:
    if mode not in ("freeze", "run", "replay"):
        raise ValueError("unknown action")
    start = perf_counter_ns()
    cpu = process_time_ns()
    os.umask(0o077)
    cohort.prepare(download=False)
    table = json.loads(cohort.INDEX.read_bytes())["mixtures"]
    rows = cohort.sources()
    config = configuration()
    pcm = {raw["code"]: audio(raw) for raw in table}
    lock = dict(config=config, pcm={k: source.sha(x) for k, x in pcm.items()})
    if mode == "freeze":
        write(LOCK, lock)
        return
    check(
        LOCK,
        source.sha(
            (
                json.dumps(lock, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n"
            ).encode()
        ),
    )
    good: dict[str, Features] = {}
    traces: Row = {}
    model: Session | None = None
    calls = 0
    with private_directory(CACHE, create=mode == "run"), lock_job(CACHE):
        for row in rows:
            code = row.code
            key = fingerprint(digest(LOCK), code, lock["pcm"][code])
            hit = recall(CACHE, key)
            if hit is None:
                if mode != "run":
                    raise ValueError("missing turn")
                if model is None:
                    model = open_model((ROOT / MODEL).read_bytes())
                observe(CACHE, key, model, pcm[code])
                calls += 1
                hit = recall(CACHE, key)
            if hit is None:
                raise ValueError("incomplete execution")
            turn, f = hit
            traces[code] = turn.model_dump()
            if f is not None:
                good[code] = f
    print(
        len(good),
        "successful of",
        len(rows),
        "mixtures",
        calls,
        "new calls",
        sum(t["elapsed_us"] for t in traces.values()),
        "original model microseconds",
    )
    result = evaluate(rows, good)
    write(REPORT, dict(lock=digest(LOCK), traces=traces, **result))
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(
        "wall ms",
        (perf_counter_ns() - start) // 1_000_000,
        "CPU ms",
        (process_time_ns() - cpu) // 1_000_000,
        "child CPU ms",
        round(1000 * (child.ru_utime + child.ru_stime)),
        "peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        child.ru_maxrss,
    )


if __name__ == "__main__":
    run(sys.argv[1])
