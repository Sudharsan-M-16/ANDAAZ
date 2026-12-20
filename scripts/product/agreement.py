"""Development-only agreement experiment on recorded CTC and large-v3 receipts."""

import base64
import os
import sys
from pathlib import Path
from time import perf_counter_ns
from typing import NamedTuple

from pydantic import TypeAdapter

from andaaz.cache import fingerprint
from andaaz.inputs import digest
from andaaz.proof import sha

from . import ctc_decode as decoder
from . import ctc_trial as ctc
from .agreement_decode import choose, combine, paths
from .ctc_assets import ROOT
from .ctc_worker import BLANK
from .events import Row, write
from .language import SpeechStudy, differences
from .navigation import check
from .ordering import read
from .transfer import RESULTS, summarize
from .transfer_compare import pair

PLAN = "752098bba71d2ded02cc1ae5786975eaaeb1b18966919417e7070927bd169932"
CONTROL = "f6164287b4de1ba87165a96011133cbbc9e89f18277cdb131e3fd6c3d7837f77"
LOCK = RESULTS / "agreement-inputs.json"
REPORT = RESULTS / "agreement-results.json"


class Input(NamedTuple):
    frames: list[decoder.Step]
    teacher: str


def verify(saved: Row, identity: Row, ref: str, text: str) -> None:
    expected = dict(
        **identity,
        reference_sha256=sha(ref),
        prediction_sha256=sha(text),
        error=None,
        **differences(ref, text),
    )
    if any(saved[k] != v for k, v in expected.items()):
        raise ValueError("control changed")


def restore(
    lang: str,
    base: Row,
    sample: ctc.Sample,
    group: Row,
    index: int,
    engine: SpeechStudy,
    vocab: list[str],
) -> Input:
    name, ref, audio = sample
    answer, info = engine.turn(audio, lang)
    teacher = " ".join(segment.text.strip() for segment in answer.segments)
    common = dict(
        language=lang,
        audio_sha256=base["audio_sha256"],
        duration_ms=base["duration_ms"],
        file_sha256=name,
    )
    if any(base[k] != v for k, v in info.items()):
        raise ValueError("changed large-v3 receipt")
    verify(base, common | dict(receipt_sha256=info["receipt_sha256"]), ref, teacher)
    key = fingerprint(digest(ctc.LOCK), lang, common["audio_sha256"])
    turn = ctc.restored(ctc.CACHE, key)
    if turn is None or turn.error or not turn.data:
        raise ValueError("unavailable CTC receipt")
    frames = decoder.steps(base64.b64decode(turn.data, validate=True))
    identity = common | dict(
        receipt_sha256=digest(ctc.CACHE / (key + ".json")),
        features_sha256=turn.features,
        steps=len(frames),
    )
    for method, select in [("greedy", decoder.greedy), ("beam", decoder.beam)]:
        verify(group[method]["rows"][index], identity, ref, decoder.decode(select(frames), vocab))
    return Input(frames, teacher)


def enroll(
    corpus: ctc.Corpus, previous: Row, vocab: list[str], *, freeze: bool
) -> dict[str, list[Input]]:
    engine = SpeechStudy(offline=True, large=True)
    inputs: dict[str, list[Input]] = {}
    receipts: Row = {}
    for lang, (samples, controls) in corpus.items():
        group = previous[lang]
        inputs[lang] = [
            restore(lang, base, sample, group, i, engine, vocab)
            for i, (base, sample) in enumerate(zip(controls, samples, strict=True))
        ]
        receipts[lang] = [
            [base["audio_sha256"], base["receipt_sha256"], current["receipt_sha256"]]
            for base, current in zip(controls, group["greedy"]["rows"], strict=True)
        ]
        print(
            lang,
            len(inputs[lang]),
            "paired recognitions and all three baselines verified",
            flush=True,
        )
    if (engine.cached, engine.fresh, engine.model) != (64, 0, None):
        raise ValueError("unrecognized study source")
    scripts = [Path("scripts/product") / f"{name}.py" for name in ("agreement", "agreement_decode")]
    doc = dict(
        plan=PLAN,
        original=digest(ctc.LOCK),
        control=CONTROL,
        receipts=receipts,
        code={str(p): digest(p) for p in scripts},
    )
    if freeze:
        write(LOCK, doc)
    if LOCK.is_symlink() or read(LOCK) != doc:
        raise ValueError("invalid decoder enrollment")
    return inputs


def decode(items: list[Input], vocab: list[str]) -> list[dict[str, str]]:
    return [choose(combine(paths(s.frames), vocab), s.teacher) for s in items]


def scores(
    corpus: tuple[list[ctc.Sample], list[Row]], previous: Row, selections: list[dict[str, str]]
) -> Row:
    population, bases = corpus
    comparisons: Row = {k: previous[k]["rows"] for k in ("greedy", "beam")}
    output: Row = {}
    for key in ("wide", "risk", "agreement", "risk_agreement"):
        rows: list[Row] = []
        for (name, ref, _), base, item in zip(population, bases, selections, strict=True):
            text = item[key]
            rows.append(
                dict(
                    file_sha256=name,
                    audio_sha256=base["audio_sha256"],
                    reference_sha256=sha(ref),
                    duration_ms=base["duration_ms"],
                    prediction_sha256=sha(text),
                    error=None,
                    **differences(ref, text),
                )
            )
        stats = summarize([row | {"elapsed_ms": 0} for row in rows])
        del stats["elapsed_ms"]
        contrasts = {k: pair(other, rows) for k, other in comparisons.items()}
        output[key] = dict(summary=stats, rows=rows, pairs=contrasts)
        if key in ("wide", "risk"):
            comparisons[key] = rows
    candidate = output["agreement"]
    summary = candidate["summary"]
    output["follow"] = summary["empty"] == summary["errors"] == 0 and all(
        candidate["pairs"][k]["paired_wer_delta95"][1] < 0
        and candidate["pairs"][k]["edits"] < 0
        and summary["codepoint_edits"] < sum(r["codepoint_edits"] for r in comparisons[k])
        for k in ("greedy", "beam", "wide")
    )
    return output


def main(action: str) -> None:
    if action not in ("freeze", "score", "replay"):
        raise ValueError("unknown agreement phase")
    check(RESULTS / "agreement-protocol.md", PLAN)
    check(ctc.REPORT, CONTROL)
    corpus = ctc.inputs(freeze=False)
    original = read(ctc.REPORT)
    if original["lock"] != digest(ctc.LOCK):
        raise ValueError("changed CTC lock")
    previous = original["partitions"]
    vocab = TypeAdapter(list[str]).validate_json((ROOT / "tokens.json").read_bytes(), strict=True)
    if len(vocab) != BLANK or any(not 1 <= len(t) <= 32 for t in vocab):
        raise ValueError("bad token binding")
    inputs = enroll(corpus, previous, vocab, freeze=action == "freeze")
    if action == "freeze":
        return
    if action == "replay" and not REPORT.is_file():
        raise ValueError("missing agreement result")
    before = perf_counter_ns()
    outputs = {lang: decode(items, vocab) for lang, items in inputs.items()}
    print(
        "combined decoding ms",
        (perf_counter_ns() - before) // 1_000_000,
        "new model calls",
        0,
        flush=True,
    )
    partitions: Row = {}
    for lang, items in outputs.items():
        result = scores(corpus[lang], previous[lang], items)
        partitions[lang] = result
        for key in ("wide", "agreement", "risk", "risk_agreement"):
            stats = result[key]["summary"]
            print(
                lang,
                key,
                stats["word_edits"],
                "/",
                stats["words"],
                "character edits",
                stats["codepoint_edits"],
            )
        print(lang, "primary follow-up", result["follow"])
    write(REPORT, dict(lock=digest(LOCK), partitions=partitions))


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1] if len(sys.argv) == 2 else "")
