"""Measure whole-recording admission without mistaking a voice for cooking instructions."""

import hashlib
import json
import os
import resource
import sys
from collections import Counter
from importlib.metadata import version
from time import perf_counter_ns
from typing import Any

import numpy as np
from numpy.typing import NDArray
from pydantic import Field, ValidationError
from scripts.rc2.media import BASE, DEV, once
from scripts.rc2.profile import TimedSegment, Word, recording

from andaaz.cache import fingerprint, load, store
from andaaz.contracts import Asr, Digest, Record, Transcript, Utterance
from andaaz.evidence import detect
from andaaz.inputs import ASR_REVISION, digest
from andaaz.media import AUDIO
from andaaz.speech import pcm, recognize
from andaaz.voice import OPTIONS, VAD_SHA256, Intervals, activity, intervals

from .controls import CONTROLS, ROOT, prepare
from .language import SETTINGS, assets, cases
from .vision import PUBLIC

Row = dict[str, Any]


class Measurement(Record):
    signal: Digest
    config: Digest
    spans: Intervals
    vad_ms: int = Field(ge=0)
    decoder_ms: int | None = Field(ge=0)
    segments: tuple[TimedSegment, ...] | None = Field(max_length=200)
    rss_kib: int = Field(gt=0)


def decode(data: NDArray[np.float32]) -> tuple[TimedSegment, ...]:
    return tuple(
        TimedSegment(
            start=s.start,
            end=s.end,
            text=s.text,
            words=tuple(
                Word(text=w.word, start_ms=round(w.start * 1000), end_ms=round(w.end * 1000))
                for w in (getattr(s, "words", None) or ())
            ),
        )
        for s in recognize(data)
    )


def profile(name: str, label: str, data: NDArray[np.float32], config: str, *, live: bool) -> Row:
    signal = hashlib.sha256(data.tobytes()).hexdigest()
    key = fingerprint(name, label, signal, config)
    output = ROOT / (key + ".json")
    raw = load(output)
    above_floor = float((data * data).mean()) >= 1e-8
    baseline = label == "negative" and above_floor
    if raw is None:
        if not live:
            raise ValueError("missing development observation")
        (ROOT / (key + ".reserved")).touch(exist_ok=False)
        t = perf_counter_ns()
        spans = activity(data) if above_floor else ()
        elapsed = (perf_counter_ns() - t) // 1_000_000
        start = perf_counter_ns()
        lines = decode(data) if baseline else None
        took = (perf_counter_ns() - start) // 1_000_000 if baseline else None
        if hashlib.sha256(data.tobytes()).hexdigest() != signal:
            raise ValueError("audio changed")
        row = Measurement(
            signal=signal,
            config=config,
            spans=spans,
            vad_ms=elapsed,
            decoder_ms=took,
            segments=lines,
            rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        )
        store(output, row.model_dump_json())
    else:
        row = Measurement.model_validate_json(raw)
    intervals([dict(start=a, end=b) for a, b in row.spans], len(data))
    if (
        (row.signal, row.config) != (signal, config)
        or (not above_floor and row.spans)
        or (baseline != (row.segments is not None) or baseline != (row.decoder_ms is not None))
    ):
        raise ValueError("mismatched activity record")
    state = "speech control" if label != "negative" else "below floor"
    cues = None
    if row.segments is not None:
        state = "empty" if not row.segments else "invalid"
        cues = 0
        if row.segments:
            try:
                length = round(len(data) / 16)
                transcript = Transcript(
                    source_sha256=CONTROLS[name][-1],
                    provenance=Asr(
                        kind="asr",
                        engine="faster-whisper",
                        version=version("faster-whisper"),
                        model="Systran/faster-whisper-small.en",
                        revision=ASR_REVISION,
                        config_sha256=fingerprint(
                            "local-v1-english-int8-cpu6-words-beam5-temp0-unmerged",
                            version("ctranslate2"),
                        ),
                        audio_sha256=digest(ROOT / name / AUDIO),
                    ),
                    utterances=tuple(
                        Utterance(
                            start_ms=round(r.start * 1000),
                            end_ms=round(r.end * 1000),
                            text=r.text.strip(),
                        )
                        for r in row.segments
                    ),
                )
                if transcript.utterances[-1].end_ms <= length:
                    cues = len(detect(transcript))
                    state = "passed transcript"
            except ValidationError:
                state = "invalid"
    print(
        name[:14],
        label,
        "above floor",
        above_floor,
        "spans",
        len(row.spans),
        state,
        "fresh" if raw is None else "cached",
        flush=True,
    )
    return dict(
        name=name,
        label=label,
        samples=len(data),
        above_floor=above_floor,
        admitted=bool(row.spans),
        span_count=len(row.spans),
        speech_samples=sum(b - a for a, b in row.spans),
        vad_ms=row.vad_ms,
        decoder_ms=row.decoder_ms,
        baseline=state,
        raw_lines=len(row.segments) if row.segments is not None else None,
        baseline_cues=cues,
        source_pcm_sha256=signal,
        receipt_sha256=digest(output),
        rss_kib=row.rss_kib,
    )


def main(live: bool) -> None:
    os.umask(0o077)
    specs = dict(
        faster_whisper=version("faster-whisper"),
        onnxruntime=version("onnxruntime"),
        ctranslate2=version("ctranslate2"),
        engine=ASR_REVISION,
        settings=SETTINGS,
        decoder="small.en-int8-cpu6",
        vad=VAD_SHA256,
        options=OPTIONS,
        minimum_power=1e-8,
    )
    config = fingerprint(specs)
    rows: list[Row] = []
    assets()
    for name in CONTROLS:
        source = prepare(name)
        rows.append(
            profile(name, "negative", pcm(ROOT / name / AUDIO, source.end_ms), config, live=live)
        )
    for name in DEV:
        audio = pcm(BASE / name / AUDIO, recording(name).length_ms)
        rows.append(profile(name, "en", audio, config, live=live))
    for key, _, samples in cases():
        rows.append(profile(key, "ta", samples, config, live=live))
    if len({r["source_pcm_sha256"] for r in rows}) != 37:
        raise ValueError("unexpected control set")
    counts: dict[str, dict[str, int]] = {}
    for condition in ("negative", "en", "ta"):
        values = Counter[str]()
        for row in rows:
            if row["label"] == condition:
                values.update(
                    total=1,
                    above_floor=int(row["above_floor"]),
                    admitted=int(row["admitted"]),
                    vad_ms=row["vad_ms"],
                )
        print(condition, dict(values))
        counts[condition] = dict(values)
    report = dict(protocol=specs, counts=counts, rows=rows)
    once(PUBLIC / "quiet-results.json", json.dumps(report, indent=2) + "\n")
    print(
        "baseline decoder ms",
        sum(r["decoder_ms"] or 0 for r in rows),
        "process peak KiB",
        max(r["rss_kib"] for r in rows),
        "vision calls 0",
    )


if __name__ == "__main__":
    if sys.argv[1:] not in (["run"], ["verify"]):
        raise SystemExit(2)
    main(sys.argv[1] == "run")
