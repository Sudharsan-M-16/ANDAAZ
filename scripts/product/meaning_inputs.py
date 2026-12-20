"""Build the registered development comparison. No model initialization or audio reads."""

import csv
import json
from dataclasses import dataclass
from itertools import permutations
from pathlib import Path
from typing import Any

from scripts.library import development
from scripts.rc2.media import DEV, once

from andaaz.cache import fingerprint, load
from andaaz.inputs import digest
from andaaz.library import Shelf
from andaaz.meaning import CONFIG, PINS, REV
from andaaz.proof import sha
from andaaz.session import checked_file

from .language import CACHE, Answer
from .language_assets import FLEURS, LANDING, SPECS, verify
from .meaning_assets import ASSETS, ROOT
from .transfer import SOURCES

DOCS = Path("docs/evaluation/product")
LOCK = DOCS / "meaning-freeze.json"
LANGS = ("en", "ta", "hi")
DECODERS = ("small", "large-v3")
SCRIPTS = ("en", "ta", "hi", "ta-en")
type Row = dict[str, Any]
type Table = dict[str, str]


@dataclass(frozen=True)
class Search:
    key: str
    group: str
    language: str
    intent: str
    book: int
    text: str
    labels: tuple[int, ...]


def prompts(shelf: Shelf) -> list[Search]:
    old = json.loads(checked_file(DOCS / "lookup-cases.json"))
    doc = json.loads(checked_file(DOCS / "meaning-queries.json"))
    if (
        tuple(doc["titles"]) != DEV
        or doc["origin"] != old["origin"]
        or doc["origin"] != "provisional-ai"
    ):
        raise ValueError("unregistered searches")
    tasks = [
        Search(f"L{i}", "legacy", "mixed", f"L{i}", DEV.index(name), q, tuple(labels))
        for i, (name, q, labels) in enumerate(old["retrieval"])
    ]
    for i, (name, labels, *translations) in enumerate(doc["intentions"]):
        for lang, q in zip(SCRIPTS, translations, strict=True):
            tasks.append(
                Search(f"Q{i}-{lang}", "related", lang, f"Q{i}", DEV.index(name), q, tuple(labels))
            )
    tasks.extend(
        Search(f"A{i}", "absent", SCRIPTS[i // 4], f"A{i}", -1, q, ())
        for i, q in enumerate(doc["absent"])
    )
    if [len(old["retrieval"]), len(doc["intentions"]), len(doc["absent"])] != [32, 15, 12] or any(
        not 1 <= len(s.text) <= 128
        or (
            s.book >= 0
            and (
                not s.labels
                or len(set(s.labels)) != len(s.labels)
                or any(not 0 <= n < len(shelf.chapters[s.book].quotes) for n in s.labels)
            )
        )
        for s in tasks
    ):
        raise ValueError("incorrect trial cases")
    return tasks


def paired(lang: str) -> tuple[Table, dict[str, Table], str]:
    name = {"en": "en_us", "ta": "fleurs", "hi": "hi_in"}[lang]
    tsv = LANDING / name / "dev.tsv"
    fingerprint_tsv = verify(
        tsv, *(SPECS["data/ta_in/dev.tsv"] if lang == "ta" else SOURCES[name]["dev.tsv"])
    )
    references: Table = {}
    audio: dict[str, tuple[str, str]] = {}
    with tsv.open(encoding="utf-8", newline="") as f:
        for k, filename, original, normalized, *rest in csv.reader(f, delimiter="\t"):
            if (
                len(rest) != 3
                or not k.isdecimal()
                or not original.strip()
                or references.setdefault(k, original) != original
                or sha(filename) in audio
            ):
                raise ValueError("inconsistent language rows")
            audio[sha(filename)] = (k, sha(normalized))
    if len(references) != (126 if lang == "hi" else 150):
        raise ValueError("wrong FLEURS development population")
    hypotheses: dict[str, Table] = {}
    for decoder in DECODERS:
        trial = (
            ("language-results" if decoder == "small" else "large-results")
            if lang == "ta"
            else "transfer-" + decoder
        )
        stored = json.loads(checked_file(DOCS / (trial + ".json")))
        rows = stored["ta"]["cases"] if lang == "ta" else stored["partitions"][name]["rows"]
        results: Table = {}
        for r in rows:
            sid, reference = audio[r["file_sha256"]]
            key = fingerprint(stored["config"], r["audio_sha256"], lang)
            path = CACHE / (key + ".json")
            if (
                any(x.is_symlink() for x in (path, *path.parents))
                or reference != r["reference_sha256"]
                or digest(path) != r["receipt_sha256"]
                or sid in results
            ):
                raise ValueError("changed recognition evidence")
            raw = load(path)
            if raw is None:
                raise ValueError("missing cached transcript")
            decoded = Answer.model_validate_json(raw)
            text = " ".join(s.text.strip() for s in decoded.segments)
            if sha(text) != r["prediction_sha256"] or decoded.error != r["error"]:
                raise ValueError("invalid recognition binding")
            results[sid] = "" if decoded.error else text
        hypotheses[decoder] = results
    if (
        len(hypotheses["small"]) != 32
        or hypotheses["small"].keys() != hypotheses["large-v3"].keys()
    ):
        raise ValueError("unpaired decoder comparison")
    return references, hypotheses, fingerprint_tsv


@dataclass
class Inputs:
    clean: dict[str, Table]
    recognized: dict[str, dict[str, Table]]
    shelf: Shelf
    queries: list[Search]


def collect() -> tuple[Inputs, Row]:
    clean: dict[str, Table] = {}
    recognized: dict[str, dict[str, Table]] = {}
    files: Table = {}
    for lang in LANGS:
        clean[lang], recognized[lang], files[lang] = paired(lang)
    alignments: Row = {}
    for a, b in permutations(LANGS, 2):
        source, target = clean[a], clean[b]
        spoken = recognized[a]["small"]
        alignments[f"{a}-{b}"] = dict(
            target=len(target),
            common=len(source.keys() & target.keys()),
            missing=sorted(source.keys() - target.keys()),
            paired_speech=len(spoken.keys() & target.keys()),
            missing_speech=sorted(spoken.keys() - target.keys()),
        )
    shelf = Shelf(chapters=tuple(b.chapter for b in development()))
    searches = prompts(shelf)
    if [len(c.quotes) for c in shelf.chapters] != [5, 18, 22]:
        raise ValueError("changed development transcripts")
    for m, (n, d) in ASSETS.items():
        verify(ROOT / Path(m).name, n, d)
    paths = [
        DOCS / f
        for f in (
            "meaning-protocol.md",
            "meaning-queries.json",
            "lookup-cases.json",
            "language-results.json",
            "large-results.json",
            "transfer-small.json",
            "transfer-large-v3.json",
        )
    ]
    paths.extend(
        Path("frontend/src/books") / (m + ".ts")
        for m in ("retrieval", "topics", "catalog", "observations", "measurements")
    )
    paths.extend(
        map(
            Path,
            (
                "src/andaaz/culinary_terms.json",
                "src/andaaz/meaning.py",
                "scripts/product/meaning_inputs.py",
                "scripts/product/meaning_assets.py",
                "scripts/product/meaning_score.py",
                "scripts/product/meaning_trial.py",
                "scripts/product/meaning_control.mjs",
            ),
        )
    )
    lock = dict(
        revision=REV,
        assets=ASSETS,
        pins=PINS,
        config=CONFIG,
        language_source=FLEURS,
        tsv=files,
        alignment=alignments,
        inputs=fingerprint(clean, recognized),
        recordings=list(DEV),
        speech=[c.speech for c in shelf.chapters],
        queries=len(searches),
        files={str(p): digest(p) for p in paths},
    )
    return Inputs(clean, recognized, shelf, searches), lock


def locked() -> Inputs:
    data, lock = collect()
    if json.loads(checked_file(LOCK)) != json.loads(json.dumps(lock)):
        raise ValueError("different protocol, assets, labels, code or population")
    return data


if __name__ == "__main__":
    _, lock = collect()
    once(LOCK, json.dumps(lock, sort_keys=True, indent=2) + "\n")
    print("Frozen protocol", digest(LOCK), "search probes", lock["queries"])
    for pair, v in lock["alignment"].items():
        print(
            pair,
            "eligible",
            v["common"],
            "out of",
            v["common"] + len(v["missing"]),
            "ASR",
            v["paired_speech"],
            "/32",
        )
