"""Private development ASR benchmark. Offline unless the separate assets command is used."""

import csv
import hashlib
import json
import os
import re
import resource
import struct
import sys
import tarfile
import unicodedata
from collections import Counter
from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns
from typing import Any

import numpy as np
from numpy.typing import NDArray
from pydantic import Field
from scripts.rc2.media import BASE, DEV, once, references
from scripts.rc2.profile import TimedSegment, Word, recording

from andaaz.cache import fingerprint, load, store
from andaaz.contracts import Record
from andaaz.inputs import ASR_FILES, digest, speech_model
from andaaz.media import AUDIO
from andaaz.proof import sha
from andaaz.speech import pcm

from .language_assets import ASR, FLEURS, LANDING, LARGE, LARGE_FOLDER, MODEL, SPEECH, assets
from .speech import PUBLIC, speech

Row = dict[str, Any]
CACHE = LANDING / "turns"
SETTINGS = dict(beam_size=5, temperature=0.0, word_timestamps=True, condition_on_previous_text=True)


def normalize(text: str) -> str:
    n = unicodedata.normalize("NFC", text).casefold()
    return " ".join("".join(" " if unicodedata.category(c)[0] == "P" else c for c in n).split())


def edits(a: Sequence[str], b: Sequence[str]) -> int:
    prev = list(range(len(b) + 1))
    for i, c in enumerate(a, 1):
        line = [i]
        for j, d in enumerate(b, 1):
            line.append(min(line[-1] + 1, prev[j] + 1, prev[j - 1] + int(c != d)))
        prev = line
    return prev[-1]


def differences(original: str, actual: str) -> dict[str, int]:
    ref = normalize(original)
    pred = normalize(actual)
    if not ref:
        raise ValueError("empty reference")
    left = ref.replace(" ", "")
    right = pred.replace(" ", "")
    return dict(
        word_edits=edits(ref.split(), pred.split()),
        words=len(ref.split()),
        codepoint_edits=edits(left, right),
        codepoints=len(left),
        exact=int(ref == pred),
        empty=int(not pred),
    )


def checked_audio(data: bytes, count: int) -> NDArray[np.float32]:
    # FLEURS supplies mono 16 kHz IEEE float PCM with a fixed 58-byte header.
    header = struct.pack(
        "<4sI8sIHHIIHHH4sII4sI",
        b"RIFF",
        50 + 4 * count,
        b"WAVEfmt ",
        18,
        3,
        1,
        16000,
        64000,
        4,
        32,
        0,
        b"fact",
        4,
        count,
        b"data",
        4 * count,
    )
    if not 1 <= count <= 800000 or data[:58] != header or len(data) != 58 + 4 * count:
        raise ValueError("unexpected FLEURS member format")
    a = np.frombuffer(data, dtype="<f4", offset=58).copy()
    if not np.isfinite(a).all() or np.abs(a).max() > 2:
        raise ValueError("invalid PCM")
    return a


def cases(folder: Path = SPEECH) -> list[tuple[str, str, NDArray[np.float32]]]:
    with (folder / "dev.tsv").open(encoding="utf-8", newline="") as stream:
        ordered = sorted(csv.reader(stream, delimiter="\t"), key=lambda r: sha(r[1]))
    selected: dict[str, list[str]] = {}
    for row in ordered:
        if len(row) != 7 or not re.fullmatch(r"\d{1,22}\.wav", row[1]):
            raise ValueError("unknown FLEURS line")
        selected.setdefault(row[0], row)
        if len(selected) == 32:
            break
    want = {"dev/" + r[1]: r for r in selected.values()}
    sounds: dict[str, NDArray[np.float32]] = {}
    with tarfile.open(folder / "dev.tar.gz", "r|gz") as archive:
        for m in archive:
            if m.name not in want:
                continue
            if not m.isfile() or m.name in sounds or m.size > 3200058:
                raise ValueError("unsafe speech member")
            member = archive.extractfile(m)
            if member is None:
                raise ValueError("unreadable member")
            with member:
                sounds[m.name] = checked_audio(member.read(m.size), int(want[m.name][5]))
    if len(want) != 32 or sounds.keys() != want.keys():
        raise ValueError("missing examples")
    return [(sha(r[1]), r[3], sounds[name]) for name, r in want.items()]


class Answer(Record):
    language: str = Field(max_length=10)
    elapsed_ms: int = Field(ge=0)
    error: str | None
    segments: tuple[TimedSegment, ...] = Field(max_length=200)


class SpeechStudy:
    def __init__(self, offline: bool, *, large: bool = False, english: bool = False) -> None:
        self.offline = offline
        self.large = large
        if large and english:
            raise ValueError("conflicting speech engines")
        self.folder = speech_model() if english else LARGE_FOLDER if large else MODEL
        self.digests = ASR_FILES.copy() if english else assets(large=large)
        if english and set(f.name for f in self.folder.iterdir()) != set(ASR_FILES):
            raise ValueError("unreviewed speech assets")
        self.config = fingerprint(
            self.digests, version("faster-whisper"), version("ctranslate2"), SETTINGS, "cpu-int8-6"
        )
        self.model: Any = None
        self.fresh = 0
        self.cached = 0

    def turn(self, audio: NDArray[np.float32], language: str | None) -> tuple[Answer, Row]:
        signal = hashlib.sha256(audio.tobytes()).hexdigest()
        key = fingerprint(self.config, signal, language)
        path = CACHE / (key + ".json")
        if any(p.is_symlink() for p in (path, *path.parents)):
            raise ValueError("linked ASR output")
        raw = load(path)
        if raw is None:
            if self.offline:
                raise ValueError("ASR receipt missing")
            if self.model is None:
                from importlib import import_module

                self.model = import_module("faster_whisper").WhisperModel(
                    str(self.folder),
                    device="cpu",
                    compute_type="int8",
                    cpu_threads=6,
                    local_files_only=True,
                )
            CACHE.mkdir(exist_ok=True, mode=0o700)
            with (CACHE / ("reserved-" + key)).open("x") as f:
                f.write(key)
            start = perf_counter_ns()
            try:
                segments, info = self.model.transcribe(audio, language=language, **SETTINGS)
                output = tuple(
                    TimedSegment(
                        start=s.start,
                        end=s.end,
                        text=s.text,
                        words=tuple(
                            Word(
                                text=w.word,
                                start_ms=round(w.start * 1000),
                                end_ms=round(w.end * 1000),
                            )
                            for w in (s.words or ())
                        ),
                    )
                    for s in segments
                )
                error = None
                detected = info.language
            except (ValueError, RuntimeError, OSError) as exc:
                output = ()
                error = type(exc).__name__
                detected = "unknown"
            answer = Answer(
                segments=output,
                language=detected,
                elapsed_ms=(perf_counter_ns() - start) // 1000000,
                error=error,
            )
            store(path, answer.model_dump_json())
            self.fresh += 1
        else:
            answer = Answer.model_validate_json(raw)
            self.cached += 1
        marker = CACHE / ("reserved-" + key)
        if (
            marker.is_symlink()
            or not marker.is_file()
            or marker.stat().st_size != 64
            or marker.read_text() != key
        ):
            raise ValueError("wrong ASR reservation")
        return answer, dict(
            receipt_sha256=digest(path),
            audio_sha256=signal,
            duration_ms=round(len(audio) / 16),
            language=answer.language,
            elapsed_ms=answer.elapsed_ms,
            error=answer.error,
        )

    def study(self) -> Row:
        rows = cases()
        summary: Row = dict(
            revision=LARGE if self.large else ASR,
            dataset=FLEURS,
            assets=self.digests,
            config=self.config,
            origin="development",
        )
        for lang in ("ta", None):
            results: list[Row] = []
            counts: Counter[str] = Counter()
            for key, ref, samples in rows:
                answer, run = self.turn(samples, lang)
                text = " ".join(s.text.strip() for s in answer.segments)
                scores = differences(ref, text)
                counts.update(scores)
                counts.update(
                    samples=1,
                    elapsed_ms=answer.elapsed_ms,
                    duration_ms=run["duration_ms"],
                    errors=int(bool(answer.error)),
                    language_ta=int(answer.language == "ta"),
                )
                results.append(
                    dict(
                        file_sha256=key,
                        reference_sha256=sha(ref),
                        prediction_sha256=sha(text),
                        **run,
                        **scores,
                    )
                )
                if len(results) % 8 == 0:
                    print(
                        lang or "auto",
                        len(results),
                        "fresh",
                        self.fresh,
                        "replay",
                        self.cached,
                        flush=True,
                    )
            summary[lang or "auto"] = dict(counts=dict(counts), cases=results)
            print(lang or "auto", dict(counts), flush=True)
        english: Row = {}
        for name in DEV:
            raw = recording(name)
            before, _, _ = speech(raw, references(name).rows)
            answer, run = self.turn(pcm(BASE / name / AUDIO, raw.length_ms), "en")
            after, _, _ = speech(
                raw.model_copy(update={"segments": answer.segments}), references(name).rows
            )
            english[name] = dict(run=run, original=before, multilingual=after)
            label = "large-v3" if self.large else "small"
            print(name, "cached small.en", before["counts"], label, after["counts"], flush=True)
        summary["english"] = english
        print(
            "fresh",
            self.fresh,
            "cached",
            self.cached,
            "Python peak RSS KiB",
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        )
        return summary


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] not in (["run"], ["verify"], ["run", "large"], ["verify", "large"]):
        raise SystemExit("use run or verify")
    large = sys.argv[-1] == "large"
    report = SpeechStudy(offline=sys.argv[1] == "verify", large=large).study()
    once(
        PUBLIC / ("large-results.json" if large else "language-results.json"),
        json.dumps(report, indent=2, allow_nan=False) + "\n",
    )
