"""Keep development grades out of a CPU-only image/text encoder and lock every input."""

import hashlib
import os
import re
import resource
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter, process_time
from typing import Annotated

from pydantic import Field, model_validator
from scripts.rc2.media import DEV

from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Record
from andaaz.inputs import digest
from andaaz.operations import Operation
from andaaz.sequence import FACTS, Feature

from .dual_assets import ASSETS, REV, TEXT, VISION
from .dual_encoder import CONFIG, VERSIONS, Encoder, Vector, canonical, resize, similarity
from .events import Row, sample, write
from .navigation import check
from .ordering import read
from .sequence_inputs import INPUTS, operations
from .sequence_trial import LABELS, OUTPUT, RESULT, validate
from .sheets import pixels
from .vision import PUBLIC

RULES = PUBLIC / "dual-protocol.md"
PIN = PUBLIC / "dual-lock.json"
EXPORT = PUBLIC / "dual-similarities.json"
LOCKED = {
    RULES: "59a04e6e03e6506506eebd9ce1546c9db60feeafb529930b3093fbad57accae6",
    INPUTS: "5713e400d33255cb7df08505eb338c60a2902e90757f8bb9299d9f9e9c1cdbea",
    LABELS: "8b017455b476ffdae67123ec98ea2d5c22d87eab4e138c4dea030728db9f576f",
    RESULT: "03401e3450a7c7d38ef395df43fd9237cfcc20cc8a8c475b1a441711dc64a415",
    OUTPUT: "988194b490037f1977372aa1fc48bade7e7dd1752d11ab8f20a9548ff9ecc5c3",
}
CATEGORIES: tuple[Feature, ...] = tuple(k for k in FACTS if k != "unknown")
CONCEPTS = (*[FACTS[k] for k in CATEGORIES], "a cooking video")
_BOUNDARY = re.compile(r"[,.;:!?]|\b(?:and|or|then|now|but|next)\b", re.I)
type Score = Annotated[int, Field(ge=-1000000, le=1000000)]
type Six = Annotated[tuple[Score, ...], Field(min_length=6, max_length=6)]
type Frame = Annotated[tuple[Score, ...], Field(min_length=10, max_length=10)]


class Scores(Record):
    word: int = Field(ge=0, lt=100000)
    times: tuple[int, ...] = Field(min_length=6, max_length=6)
    raw: Six
    action: Six
    features: tuple[Frame, ...] = Field(min_length=6, max_length=6)

    @model_validator(mode="after")
    def chronology(self) -> "Scores":
        if tuple(sorted(set(self.times))) != self.times or self.times[0] < 0:
            raise ValueError("invalid time order")
        return self


class Export(Record):
    lock: Digest
    recordings: dict[str, tuple[Scores, ...]]


def focus(text: str, op: Operation) -> str:
    event = op.event
    if text[event.begin : event.finish] != event.term:
        raise ValueError("unbound action")
    phrase = _BOUNDARY.split(text[event.finish :], maxsplit=1)[0]
    return " ".join(("a cooking video showing", event.term, *phrase.split()[:6]))


@dataclass(frozen=True)
class Case:
    word: int
    line: str
    phrase: str
    times: tuple[int, ...]


@dataclass(frozen=True)
class Batch:
    name: str
    proxy: str
    cases: tuple[Case, ...]
    views: dict[int, bytes]

    def manifest(self) -> Row:
        return dict(
            proxy=self.proxy,
            rows=[
                [c.word, fingerprint(canonical(c.line), canonical(c.phrase)), list(c.times)]
                for c in self.cases
            ],
            pixels=[[t, hashlib.sha256(view).hexdigest()] for t, view in self.views.items()],
        )


def enroll(name: str, inputs: list[Row]) -> Batch:
    s = sample(name)
    cases: list[Case] = []
    for op, row in zip(operations(name), inputs, strict=True):
        line = s.lines[op.event.line].text
        if op.event.word != row["word"] or list(op.window.times) != row["times"]:
            raise ValueError("different operation inventory")
        cases.append(Case(op.event.word, line, focus(line, op), op.window.times))
    ticks = sorted({t for c in cases for t in c.times})
    values = resize(list(pixels(name, ticks).values()))
    return Batch(name, s.proxy, tuple(cases), dict(zip(ticks, values, strict=True)))


def setup() -> tuple[list[Batch], Row]:
    for path, sha in LOCKED.items():
        check(path, sha)
    requests = validate()["recordings"]
    batches = [enroll(name, requests[name]) for name in DEV]
    if sum(len(b.views) for b in batches) != 246 or sum(len(b.cases) for b in batches) != 43:
        raise ValueError("changed trial")
    code = ("dual_assets", "dual_encoder", "dual_trial", "dual_score")
    spec = dict(
        origin="provisional-ai",
        revision=REV,
        config=CONFIG,
        versions=VERSIONS,
        assets={key: v[1] for key, v in ASSETS.items()},
        input_files={str(p): d for p, d in LOCKED.items()},
        code={k: digest(Path(__file__).with_name(k + ".py")) for k in code},
        categories=list(CATEGORIES),
        concepts=fingerprint(CONCEPTS),
        recordings={b.name: b.manifest() for b in batches},
    )
    return batches, spec


def compare(batch: Batch, texts: dict[str, Vector], views: dict[int, Vector]) -> Iterator[Scores]:
    for c in batch.cases:
        frames = [views[t] for t in c.times]
        yield Scores(
            word=c.word,
            times=c.times,
            raw=tuple(similarity(x, texts[c.line]) for x in frames),
            action=tuple(similarity(x, texts[c.phrase]) for x in frames),
            features=tuple(tuple(similarity(x, texts[q]) for q in CONCEPTS) for x in frames),
        )


def encode(batches: list[Batch], *, run: bool) -> Export:
    qs = dict.fromkeys(
        [*CONCEPTS, *(q for b in batches for c in b.cases for q in (c.line, c.phrase))]
    )
    model = Encoder(TEXT, run=run, limit=96)
    texts = {q: model.embed(q) for q in qs}
    print("text new/hits/inference µs", model.new, model.hits, model.micros)
    del model
    image = Encoder(VISION, run=run, limit=246)
    result: dict[str, tuple[Scores, ...]] = {}
    for b in batches:
        start = perf_counter()
        images = {t: image.embed(view) for t, view in b.views.items()}
        result[b.name] = tuple(compare(b, texts, images))
        print(
            b.name,
            len(b.cases),
            "operations",
            len(images),
            "views. Wall s",
            round(perf_counter() - start, 3),
        )
    print("image new/hits/inference µs", image.new, image.hits, image.micros)
    return Export(lock=digest(PIN), recordings=result)


def main(mode: str) -> None:
    if mode not in {"freeze", "run", "replay"}:
        raise ValueError("expected freeze, run or replay")
    os.umask(0o077)
    begin, cpu = perf_counter(), process_time()
    batches, spec = setup()
    if mode == "freeze":
        write(PIN, spec)
        print("Frozen 43 operations and 246 distinct views. No model calls.")
        return
    if PIN.is_symlink() or read(PIN) != spec:
        raise ValueError("study changed after freeze")
    if EXPORT.is_symlink() or (mode == "run") == EXPORT.exists():
        raise ValueError("expected one new run or a complete saved replay")
    output = encode(batches, run=mode == "run")
    write(EXPORT, output.model_dump(mode="json"))
    print(
        "worker wall / CPU / completed child CPU s",
        round(perf_counter() - begin, 3),
        round(process_time() - cpu, 3),
        round(os.times().children_user + os.times().children_system, 3),
        "peak worker KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "peak child KiB",
        resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
    )


if __name__ == "__main__":
    main(sys.argv[1])
