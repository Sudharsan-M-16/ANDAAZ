"""Measure language suitability separately from audibility, voice and cooking intent."""

import hashlib
import json
import os
import resource
import sys
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns
from typing import Any

from pydantic import Field
from scripts.rc2.media import BASE, DEV, once
from scripts.rc2.profile import recording

from andaaz.cache import fingerprint, load, store
from andaaz.contracts import Digest, Record, Transcript
from andaaz.evidence import detect, truncated
from andaaz.inputs import ASR_REVISION, digest
from andaaz.local import Clocks, LocalSource, Permit, WordIndex, speech_with_clocks
from andaaz.media import AUDIO
from andaaz.speech import pcm
from andaaz.voice import OPTIONS, VAD_SHA256, activity

from .controls import prepare_control
from .language_assets import ASR, MODEL, assets
from .vision import PUBLIC

ROOT = Path("artifacts/product/indic")
QUIET = "05e96ea0a6d8463a1150d1980ba35e5debc02adeec5ea3e9644aa7597d4064d6"
LANGUAGE = "910609d4d2d5bba5523764a505a21fc7f580bd97c24d630443f3c452e2b94deb"
ADDITIONS = {
    "appam": (
        "appam.ogv",
        "Making Appam",
        "UY Scuti · Commons · CC BY-SA 4.0",
        "88b62d66afe6f7a216de3b21f5daf0e494b4e373ce7bdbbb16e185b08c534cd7",
    ),
    "comrel": (
        "comrel.webm",
        "COMREL Cooking Demonstration",
        "Eloise Johnson · U.S. Navy · Commons · Public Domain Mark",
        "32e24c075d50baef74283815683a083379ac9f6b5f2d8fadcbfb1d5e5b93d290",
    ),
}
Row = dict[str, Any]


def prepare(name: str, *, build: bool = False) -> LocalSource:
    path, title, credit, identity = ADDITIONS[name]
    permit = Permit(
        authority="licensed",
        local_processing=True,
        public_use=False,
        permission_ref="docs/evaluation/product/speech-screen.md",
        sha256=identity,
        dish=title,
        credit=credit,
    )
    return prepare_control(ROOT / path, ROOT / name, permit, build=build)


def earlier() -> tuple[list[Row], list[Row]]:
    old = PUBLIC / "quiet-results.json"
    speech = PUBLIC / "language-results.json"
    if digest(old) != QUIET or digest(speech) != LANGUAGE:
        raise ValueError("different development evidence")
    labels: list[Row] = json.loads(speech.read_bytes())["auto"]["cases"]
    rows: list[Row] = json.loads(old.read_bytes())["rows"]
    if (
        len(labels) != 32
        or len(rows) != 37
        or any(
            (x["name"], x["source_pcm_sha256"], x["label"])
            != (y["file_sha256"], y["audio_sha256"], "ta")
            for x, y in zip(rows[5:], labels, strict=True)
        )
    ):
        raise ValueError("displaced control audio")
    return rows, labels


def decision(voice: bool, language: str | None) -> str:
    if not voice:
        return "no-voice"
    return "english-signal" if language == "en" else "language-unconfirmed"


class Probe(Record):
    key: Digest
    voice: bool
    language: str | None = Field(pattern=r"^[a-z]{2,3}$")
    ms: int = Field(ge=0)
    error: str | None
    transcript: Transcript | None
    clocks: Clocks | None


class Detect:
    def __init__(self, *, live: bool) -> None:
        self.live = live
        self.model: Any = None
        self.config = fingerprint(
            ASR,
            assets(),
            ASR_REVISION,
            OPTIONS,
            VAD_SHA256,
            version("ctranslate2"),
            version("faster-whisper"),
            version("onnxruntime"),
            "int8-6-first30-v1",
        )
        self.fresh = 0

    def probe(self, name: str, prior: Row | None = None) -> Row:
        if not ((name in ADDITIONS and prior is None) or (name in DEV and prior is not None)):
            raise ValueError("unregistered audio")
        source = prepare(name) if name in ADDITIONS else None
        folder = (ROOT if source else BASE) / name
        samples = pcm(folder / AUDIO, source.end_ms if source else recording(name).length_ms)
        signal = hashlib.sha256(samples.tobytes()).hexdigest()
        if prior is not None and (prior["name"] != name or prior["source_pcm_sha256"] != signal):
            raise ValueError("changed control")
        key = fingerprint(self.config, name, signal, prior)
        path = ROOT / (key + ".json")
        reserved = ROOT / (key + ".reserved")
        if any(f.is_symlink() for f in (path, reserved, *path.parents)):
            raise ValueError("linked probe")
        raw = load(path)
        if raw is None:
            if not self.live:
                raise ValueError("missing probe")
            with reserved.open("x") as marker:
                marker.write(key)
            self.fresh += 1
            start = perf_counter_ns()
            language = error = transcript = clocks = None
            voice = False
            try:
                voice = bool(activity(samples)) if prior is None else prior["admitted"]
                if voice:
                    if self.model is None:
                        self.model = import_module("faster_whisper").WhisperModel(
                            str(MODEL),
                            device="cpu",
                            compute_type="int8",
                            cpu_threads=6,
                            local_files_only=True,
                        )
                    language = str(
                        self.model.detect_language(
                            audio=samples[:480000], vad_filter=False, language_detection_segments=1
                        )[0]
                    )
                    if name == "comrel" and source and language == "en":
                        transcript, clocks = speech_with_clocks(folder, source)
            except (RuntimeError, OSError, ValueError) as exc:
                error = type(exc).__name__
            row = Probe(
                key=key,
                voice=voice,
                language=language,
                ms=(perf_counter_ns() - start) // 1_000_000,
                error=error,
                transcript=transcript,
                clocks=clocks,
            )
            store(path, row.model_dump_json())
        else:
            row = Probe.model_validate_json(raw)
        if (
            row.key != key
            or reserved.stat().st_size != 64
            or reserved.read_text() != key
            or (prior is not None and row.voice != prior["admitted"])
            or (row.error is None and (row.language is not None) != row.voice)
        ):
            raise ValueError("invalid language receipt")
        expect = name == "comrel" and row.language == "en" and row.error is None
        if (row.transcript is not None) != expect or (row.clocks is not None) != expect:
            raise ValueError("incorrect ASR treatment")
        interview = None
        if row.transcript is not None and row.clocks is not None:
            if row.transcript.source_sha256 != ADDITIONS["comrel"][-1]:
                raise ValueError("wrong interview source")
            cues = detect(row.transcript)
            interview = dict(
                lines=len(row.transcript.utterances),
                cues=len(cues),
                truncated=truncated(row.transcript),
                measures=sum(a.kind == "stated" for s in cues for a in s.amounts),
                markers=len(WordIndex.build(row.transcript, row.clocks).hits),
            )
        return dict(
            name=name,
            voice=row.voice,
            language=row.language,
            decision=decision(row.voice, row.language) if row.error is None else "error",
            error=row.error,
            elapsed_ms=row.ms,
            interview=interview,
            receipt=digest(path),
            pcm_sha256=signal,
        )


def run(*, live: bool) -> None:
    original, labels = earlier()
    trial = Detect(live=live)
    records: list[Row] = []
    for row in original[:2]:
        if row["admitted"]:
            raise ValueError("non-speech treatment changed")
        records.append(dict(name=row["name"], decision="no-voice", receipt=row["receipt_sha256"]))
    for x, y in zip(original[5:], labels, strict=True):
        records.append(
            dict(
                name=x["name"],
                voice=x["admitted"],
                language=y["language"],
                decision=decision(x["admitted"], y["language"]) if y["error"] is None else "error",
                receipt=y["receipt_sha256"],
            )
        )
    for name, prior in zip(DEV, original[2:5], strict=True):
        records.append(trial.probe(name, prior))
    for name in ADDITIONS:
        records.append(trial.probe(name))
    report = dict(
        protocol="speech-screen-v1",
        config=trial.config,
        quiet=QUIET,
        language=LANGUAGE,
        records=records,
    )
    once(PUBLIC / "speech-screen.json", json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        "fresh",
        trial.fresh,
        "retained",
        len(records) - trial.fresh,
        "errors",
        sum(x["decision"] == "error" for x in records),
        "python_peak_rss_kib",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    print(
        "Tamil English signals",
        sum(x["decision"] == "english-signal" for x in records[2:34]),
        "of 32",
    )
    for x in records[34:]:
        print(x["name"], x["voice"], x["language"], x["decision"], x["elapsed_ms"], x["interview"])


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["prepare"]:
        for item in ADDITIONS:
            prepare(item, build=True)
    elif sys.argv[1:] in (["run"], ["verify"]):
        run(live=sys.argv[1] == "run")
    else:
        raise SystemExit("choose prepare, run or verify")
