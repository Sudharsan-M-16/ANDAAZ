"""Study speech development partitions without downloading or loading repository code."""

import argparse
import hashlib
import json
import os
import platform
import random
import resource
import sys
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from time import perf_counter, process_time
from typing import Any

from scripts.rc2.media import once

from andaaz.inputs import ASR_REVISION, digest
from andaaz.proof import sha

from .language import SETTINGS, SpeechStudy, cases, differences
from .language_assets import ASR, FLEURS, LANDING, LARGE, acquire, verify

RESULTS = Path("docs/evaluation/product")
PROTOCOL = "0d9086b71f048cdda5db62d88d516a7ecdd5adeb2b84e19964dc667c1dd55447"
SOURCES = {
    "hi_in": {
        "dev.tsv": (249853, "47ef62d67bc3ccb61607649c2033d64c57f50390"),
        "audio/dev.tar.gz": (
            131741732,
            "9adbca6d6fc70e40c121910941bcd7c8906eee60b402b6d21b4bd160e20030c7",
        ),
    },
    "en_us": {
        "dev.tsv": (213065, "4fca22b561c05159f76a7249d653c3e7677103cf"),
        "audio/dev.tar.gz": (
            171250900,
            "2658fda72f199e12676ecac9415094667a4e14e149b146e568ea00b2a2f0954c",
        ),
    },
}
MODELS = {"small.en": ASR_REVISION, "small": ASR, "large-v3": LARGE}
LOCK = RESULTS / "transfer-lock.json"
type Row = dict[str, Any]


def material(part: str, *, download: bool = False) -> dict[str, str]:
    result: dict[str, str] = {}
    for path, (size, want) in SOURCES[part].items():
        file = LANDING / part / Path(path).name
        upstream = f"datasets/google/fleurs/resolve/{FLEURS}/data/{part}/{path}"
        acquire(upstream, file, size, want, download=download)
        result[path] = verify(file, size, want)
    return result


def engine(model: str, *, offline: bool) -> SpeechStudy:
    if model not in MODELS:
        raise ValueError("unregistered engine")
    return SpeechStudy(offline, english=model == "small.en", large=model == "large-v3")


def freeze() -> Row:
    if digest(RESULTS / "transfer-protocol.md") != PROTOCOL:
        raise ValueError("changed protocol")
    partitions: Row = {}
    for part in SOURCES:
        weights = material(part)
        partitions[part] = dict(
            files=weights,
            items=[
                dict(
                    file_sha256=name,
                    reference_sha256=sha(reference),
                    audio_sha256=hashlib.sha256(audio.tobytes()).hexdigest(),
                    samples=len(audio),
                )
                for name, reference, audio in cases(LANDING / part)
            ],
        )
    models: Row = {}
    for model, revision in MODELS.items():
        study = engine(model, offline=True)
        models[model] = dict(
            revision=revision,
            config=study.config,
            files={k: v for k, v in study.digests.items() if "/" not in k},
        )
    return dict(
        origin="FLEURS development",
        revision=FLEURS,
        partition=partitions,
        model=models,
        settings=SETTINGS,
        device="cpu",
        threads=6,
        precision="int8",
        protocol=PROTOCOL,
        versions={name: version(name) for name in ("faster-whisper", "ctranslate2", "numpy")},
    )


def bounds(rows: list[Row]) -> list[float]:
    if not rows or any(row["words"] <= 0 for row in rows):
        raise ValueError("missing reference words")
    rng = random.Random(20261219)
    rates: list[float] = []
    for _ in range(2000):
        sampled = rng.choices(rows, k=len(rows))
        rates.append(sum(r["word_edits"] for r in sampled) / sum(r["words"] for r in sampled))
    return [round(v, 6) for v in (sorted(rates)[49], sorted(rates)[1949])]


def summarize(rows: list[Row]) -> Row:
    counts: Counter[str] = Counter()
    for row in rows:
        counts.update(
            {
                k: row[k]
                for k in (
                    "word_edits",
                    "words",
                    "codepoint_edits",
                    "codepoints",
                    "exact",
                    "empty",
                    "elapsed_ms",
                    "duration_ms",
                )
            }
        )
        counts.update(errors=int(row["error"] is not None), cases=1)
    return dict(counts) | dict(wer95=bounds(rows))


def run(model: str, *, offline: bool) -> None:
    started, cpu = perf_counter(), process_time()
    if not LOCK.is_file() or freeze() != json.loads(LOCK.read_bytes()):
        raise ValueError("missing or changed registration")
    study = engine(model, offline=offline)
    result: Row = dict(model=model, lock=digest(LOCK), config=study.config, partitions={})
    for part in ["en_us"] if model == "small.en" else list(SOURCES):
        rows: list[Row] = []
        for name, ref, audio in cases(LANDING / part):
            answer, info = study.turn(audio, part[:2])
            text = " ".join(s.text.strip() for s in answer.segments)
            rows.append(
                dict(
                    file_sha256=name,
                    reference_sha256=sha(ref),
                    prediction_sha256=sha(text),
                    **info,
                    **differences(ref, text),
                )
            )
            if len(rows) % 8 == 0:
                print(
                    model, part, len(rows), "fresh", study.fresh, "cached", study.cached, flush=True
                )
        summary = summarize(rows)
        result["partitions"][part] = dict(summary=summary, rows=rows)
        print(model, part, summary, flush=True)
    out = RESULTS / f"transfer-{model}.json"
    if offline:
        stored = json.loads(out.read_bytes())
        if result != {k: stored[k] for k in result}:
            raise ValueError("changed scores")
    else:
        result["run"] = dict(
            fresh=study.fresh,
            cached=study.cached,
            process_seconds=round(process_time() - cpu, 3),
            wall_seconds=round(perf_counter() - started, 3),
            peak_process_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            architecture=platform.machine(),
            logical_cpus=os.cpu_count(),
        )
        if out.exists():
            raise ValueError("results already exist, use replay")
        once(out, json.dumps(result, indent=1) + "\n")
    print("report", digest(out))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("fetch", "freeze", "run", "replay"))
    parser.add_argument("model", choices=list(MODELS), nargs="?")
    args = parser.parse_args()
    os.umask(0o077)
    if args.stage == "fetch":
        for part in SOURCES:
            print(part, material(part, download=True), flush=True)
    elif args.stage == "freeze":
        once(LOCK, json.dumps(freeze(), indent=1) + "\n")
        print("lock", digest(LOCK))
    elif args.model is None:
        parser.error("choose an engine")
    else:
        run(args.model, offline=args.stage == "replay")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(str(exc)[:150])
