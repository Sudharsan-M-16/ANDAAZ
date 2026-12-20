"""Pinned development-only speech comparison. A replay starts no model or worker."""

import base64
import hashlib
import os
import resource
import sys
from contextlib import ExitStack
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from typing import Literal

from pydantic import Field, TypeAdapter

from andaaz.cache import fingerprint, load, store
from andaaz.contracts import Digest, Record
from andaaz.inputs import digest
from andaaz.proof import sha
from andaaz.session import lock_job, private_directory

from . import ctc_assets as assets
from . import ctc_decode as decoder
from .ctc_worker import BLANK, Float
from .events import Row, write
from .language import cases, differences
from .language_assets import LANDING, SPECS, SPEECH, verify
from .navigation import check
from .ordering import read
from .transfer import RESULTS, material, summarize
from .transfer_compare import pair

PLAN = "c0829060f19dd53a73a1967f69d417a6b4abcf1ec1cb6320fa6f4fe42a25047d"
BASES = {
    "ta": (
        "large-results.json",
        "cf81816d0a2c572caa1a2fb2b9698ba446a71d7bed9817c04a7694eb279df9d7",
        249,
        489,
    ),
    "hi": (
        "transfer-large-v3.json",
        "608f16cf353c9d97699b5cc56be187d90b5641277b3490c2908ecb328fdb3103",
        207,
        746,
    ),
}
PINS = {"onnxruntime": "1.32.0", "numpy": "2.5.5", "faster-whisper": "1.2.1"}
LOCK = RESULTS / "ctc-inputs.json"
REPORT = RESULTS / "ctc-results.json"
CACHE = Path("artifacts/ultimate/ctc")
type Sample = tuple[str, str, Float]
type Corpus = dict[str, tuple[list[Sample], list[Row]]]


class Turn(Record):
    key: Digest
    features: Digest
    data: str = Field(max_length=160000)
    elapsed_ms: int = Field(ge=0)
    peak_kib: int = Field(gt=0)
    error: Literal["invalid"] | None


def inputs(*, freeze: bool) -> Corpus:
    check(RESULTS / "ctc-protocol.md", PLAN)
    if any(version(k) != v for k, v in PINS.items()):
        raise ValueError("changed runtime")
    models = assets.assets()
    material("hi_in")
    for key, (n, want) in SPECS.items():
        if key.startswith("data/ta_in/"):
            verify(SPEECH / Path(key).name, n, want)
    data: Corpus = {}
    enrolled: Row = {}
    for lang, (name, expected, edits, words) in BASES.items():
        path = RESULTS / name
        check(path, expected)
        previous = read(path)
        source = SPEECH if lang == "ta" else LANDING / "hi_in"
        population = cases(source)
        controls: list[Row] = (
            previous["ta"]["cases"] if lang == "ta" else previous["partitions"]["hi_in"]["rows"]
        )
        totals = summarize(controls)
        if (len(population), totals["word_edits"], totals["words"]) != (32, edits, words):
            raise ValueError("wrong baseline")
        for (identity, ref, audio), row in zip(population, controls, strict=True):
            if (
                identity != row["file_sha256"]
                or sha(ref) != row["reference_sha256"]
                or hashlib.sha256(audio.tobytes()).hexdigest() != row["audio_sha256"]
                or round(len(audio) / 16) != row["duration_ms"]
                or row["language"] != lang
            ):
                raise ValueError("unpaired control")
        enrolled[lang] = dict(previous=expected, audio=[x["audio_sha256"] for x in controls])
        data[lang] = (population, controls)
        print(
            lang,
            len(population),
            "matched controls",
            totals["word_edits"],
            "/",
            totals["words"],
            flush=True,
        )
    code = {
        str(p): digest(p)
        for p in [
            Path("scripts/product/ctc_decode.py"),
            Path("scripts/product/ctc_worker.py"),
            Path("scripts/product/ctc_assets.py"),
            Path("scripts/product/ctc_trial.py"),
            Path("scripts/product/language.py"),
            Path("scripts/product/transfer.py"),
            Path("scripts/product/transfer_compare.py"),
        ]
    }
    doc = dict(plan=PLAN, models=models, versions=PINS, code=code, partitions=enrolled)
    if freeze:
        write(LOCK, doc)
    if LOCK.is_symlink() or doc != read(LOCK):
        raise ValueError("invalid CTC enrollment")
    print("locked", digest(LOCK), flush=True)
    return data


def restored(folder: Path, key: str) -> Turn | None:
    item = folder / (key + ".json")
    marker = folder / ("reserved-" + key)
    if any(p.is_symlink() for p in (marker, item)):
        raise ValueError("invalid CTC path")
    content = load(item)
    if content is None:
        if marker.exists():
            raise ValueError("unsettled attempt cannot replay")
        return None
    record = Turn.model_validate_json(content)
    if (
        record.key != key
        or not marker.is_file()
        or marker.stat().st_size != 64
        or marker.read_text() != key
    ):
        raise ValueError("unbound CTC receipt")
    if bool(record.data) != (record.error is None):
        raise ValueError("contradictory CTC receipt")
    return record


def partition(
    lang: str, corpus: tuple[list[Sample], list[Row]], vocab: list[str], *, online: bool
) -> Row:
    population, controls = corpus
    arms = {"greedy": decoder.greedy, "beam": decoder.beam}
    results: dict[str, list[Row]] = {m: [] for m in arms}
    costs: Row = dict(load_ms=0, features_ms=0, greedy_ms=0, beam_ms=0)
    fresh = 0
    start = perf_counter_ns()
    cpu = process_time_ns()
    with ExitStack() as stack:
        process = None
        for (_, ref, audio), base in zip(population, controls, strict=True):
            key = fingerprint(digest(LOCK), lang, base["audio_sha256"])
            item = CACHE / (key + ".json")
            turn = restored(CACHE, key)
            if turn is None:
                if not online:
                    raise ValueError("offline replay requires receipts")
                if process is None:
                    before = perf_counter_ns()
                    process = stack.enter_context(decoder.worker(lang))
                    costs["load_ms"] = (perf_counter_ns() - before) // 1000000
                before = perf_counter_ns()
                mel = decoder.features(audio)
                costs["features_ms"] += (perf_counter_ns() - before) // 1000000
                with (CACHE / ("reserved-" + key)).open("x") as f:
                    f.write(key)
                    f.flush()
                    os.fsync(f.fileno())
                before = perf_counter_ns()
                reply = decoder.forward(process, mel)
                turn = Turn(
                    key=key,
                    features=hashlib.sha256(mel.tobytes()).hexdigest(),
                    elapsed_ms=(perf_counter_ns() - before) // 1000000,
                    peak_kib=reply.rss_kib,
                    data=base64.b64encode(reply.payload).decode("ascii"),
                    error=None if reply.payload else "invalid",
                )
                store(item, turn.model_dump_json())
                fresh += 1
            raw = base64.b64decode(turn.data, validate=True)
            frames = decoder.steps(raw) if raw else []
            for method, select in arms.items():
                before = perf_counter_ns()
                text = decoder.decode(select(frames), vocab) if frames else ""
                costs[method + "_ms"] += (perf_counter_ns() - before) // 1000000
                results[method].append(
                    dict(
                        file_sha256=base["file_sha256"],
                        reference_sha256=sha(ref),
                        prediction_sha256=sha(text),
                        receipt_sha256=digest(item),
                        audio_sha256=base["audio_sha256"],
                        features_sha256=turn.features,
                        duration_ms=base["duration_ms"],
                        language=lang,
                        steps=len(frames),
                        peak_worker_kib=turn.peak_kib,
                        elapsed_ms=turn.elapsed_ms,
                        error=turn.error,
                        **differences(ref, text),
                    )
                )
            if len(results["greedy"]) % 8 == 0:
                print(lang, len(results["greedy"]), "processed", fresh, "new calls", flush=True)
    print(
        lang,
        "costs",
        costs,
        "client ms",
        (process_time_ns() - cpu) // 1000000,
        "wall ms",
        (perf_counter_ns() - start) // 1000000,
        "worker peak KiB",
        max(r["peak_worker_kib"] for r in results["greedy"]),
    )
    output: Row = {"baseline": summarize(controls)}
    for method, rows in results.items():
        changes = pair(controls, rows)
        stats = summarize(rows)
        base = output["baseline"]
        follow = (
            stats["word_edits"] < base["word_edits"]
            and stats["codepoint_edits"] < base["codepoint_edits"]
            and changes["paired_wer_delta95"][1] < 0
            and stats["errors"] == 0
            and stats["empty"] == 0
        )
        output[method] = dict(summary=stats, pair=changes, rows=rows, follow=follow)
        print(lang, method, stats, "paired", changes["paired_wer_delta95"], "investigate", follow)
    return output


def main(action: str) -> None:
    if action not in ("check", "freeze", "run", "replay"):
        raise ValueError("unknown CTC phase")
    corpus = inputs(freeze=action == "freeze")
    if action in ("check", "freeze"):
        return
    live = action == "run"
    vocab = TypeAdapter(list[str]).validate_json(
        (assets.ROOT / "tokens.json").read_bytes(), strict=True
    )
    if len(vocab) != BLANK or any(not 1 <= len(t) <= 32 for t in vocab):
        raise ValueError("invalid vocabulary")
    with private_directory(CACHE, create=live), lock_job(CACHE):
        partitions = {
            lang: partition(lang, data, vocab, online=live) for lang, data in corpus.items()
        }
        if not live and not REPORT.is_file():
            raise ValueError("missing CTC study")
        write(REPORT, dict(lock=digest(LOCK), partitions=partitions))
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(
        "child cpu ms",
        round((child.ru_utime + child.ru_stime) * 1000),
        "client peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1] if len(sys.argv) == 2 else "")
