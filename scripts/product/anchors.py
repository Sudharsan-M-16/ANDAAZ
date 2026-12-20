"""Contextual word selection on the three registered development transcripts only."""

import asyncio
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Literal

from scripts.rc2.media import DEV, once, references
from scripts.rc2.profile import Decode, recording
from scripts.rc2.trace import verify_turn

from andaaz.alignment import unique_fields
from andaaz.inputs import digest
from andaaz.proof import sha
from andaaz.scoring import SLACK
from andaaz.strands_local import MODEL

from .adapter import LARGE_MODEL
from .anchor_contract import parse
from .speech import Span, pairing, speech
from .vision import PUBLIC, config, one, safe

GRADES = "7893f3e8acda90d5265cbb5ee57ecb19aee8568d7b21f21940dfe5a526e85f40"
Row = dict[str, Any]
Mode = Literal["lexicon", "all"]
MODES: tuple[Mode, ...] = ("lexicon", "all")
INPUTS = PUBLIC / "anchor-inputs.json"
OUTPUT = PUBLIC / "anchor-results.json"


def encode(raw: Decode, mode: Mode) -> tuple[str, dict[int, tuple[int, int]]]:
    _, hits, _ = speech(raw, ())
    times = {(h.line, h.at_ms, h.end_ms) for h in hits}
    valid: dict[int, tuple[int, int]] = {}
    parts: list[str] = []
    i = 0
    for j, segment in enumerate(raw.segments):
        if (
            not segment.words
            or "".join(w.text for w in segment.words).strip() != segment.text.strip()
        ):
            raise ValueError("word stream differs from source")
        if "[" in segment.text or "]" in segment.text:
            raise ValueError("ambiguous marker syntax")
        start, end = round(segment.start * 1000), round(segment.end * 1000)
        for word in segment.words:
            text = word.text.strip()
            if (
                start <= word.start_ms < word.end_ms <= end
                and re.search("[A-Za-z]", text)
                and (mode == "all" or (j, word.start_ms, word.end_ms) in times)
            ):
                valid[i] = word.start_ms, word.end_ms
                text = f"[{i}]{text}"
            parts.append(text)
            i += 1
    text = " ".join(parts)
    if not valid or i > 400 or len(text.encode()) > 5000:
        raise ValueError("outside development input bounds")
    if mode == "lexicon" and len(valid) != len(hits):
        raise ValueError("ambiguous lexical clock")
    return text, valid


def frozen() -> dict[str, list[list[int]]]:
    path = PUBLIC / "anchor-grades.json"
    if digest(path) != GRADES:
        raise ValueError("grade identity changed")
    data: dict[str, list[list[int]]] = json.loads(path.read_bytes())["recordings"]
    if tuple(data) != DEV:
        raise ValueError("wrong development set")
    for name, groups in data.items():
        refs = references(name).rows
        flat = [i for group in groups for i in group]
        if len(groups) != len(refs) or not all(groups) or len(flat) != len(set(flat)):
            raise ValueError("expected one distinct word group per reference")
    return data


def prepare(target: Path) -> None:
    labels = frozen()
    manifest: Row = dict(grades=GRADES, config=config("anchors"), clips={})
    for name in DEV:
        raw = recording(name)
        count = sum(len(s.words) for s in raw.segments)
        if any(i < 0 or i >= count for group in labels[name] for i in group):
            raise ValueError("grade outside transcript")
        cases: Row = {}
        for mode in MODES:
            text, valid = encode(raw, mode)
            cases[mode] = dict(prompt=sha(text), eligible=list(valid))
            print(name, mode, "eligible", len(valid), "prompt bytes", len(text.encode()))
        manifest["clips"][name] = dict(source=raw.source_sha256, modes=cases, words=count)
    once(target, json.dumps(manifest, indent=2) + "\n")


def grade(
    groups: list[list[int]], eligible: dict[int, tuple[int, int]], ids: tuple[int, ...]
) -> tuple[dict[int, int], list[int]]:
    if any(i not in eligible for i in ids) or tuple(sorted(set(ids))) != ids:
        raise ValueError("unavailable selection")
    owners = {word: ref for ref, group in enumerate(groups) for word in group}
    if len(owners) != sum(map(len, groups)):
        raise ValueError("ambiguous grade")
    by_reference: dict[int, int] = {}
    extras: list[int] = []
    for i in ids:
        if i in owners and owners[i] not in by_reference:
            by_reference[owners[i]] = i
        else:
            extras.append(i)
    return by_reference, extras


def evaluate(
    name: str, groups: list[list[int]], eligible: dict[int, tuple[int, int]], ids: tuple[int, ...]
) -> Row:
    refs = references(name).rows
    correct, extras = grade(groups, eligible, ids)
    spans = tuple(Span(*eligible[i], "") for i in ids)
    temporal = pairing(refs, spans)
    results: list[Row] = []
    for j, r in enumerate(refs):
        i = correct.get(j)
        pair = temporal.get(j)
        exact = close = False
        if i is not None:
            start, end = eligible[i]
            exact = start < r.end and end > r.start
            close = exact or abs(start - r.start) <= SLACK
        results.append(
            dict(
                reference=j,
                word=i,
                exact_speech=exact,
                temporal_speech=close,
                time_only_match=ids[pair] if pair is not None else None,
                reachable=any(k in eligible for k in groups[j]),
            )
        )
    counts = dict(
        references=len(refs),
        proposed=len(ids),
        correct=len(correct),
        extra=len(extras),
        missed=len(refs) - len(correct),
        reachable=sum(r["reachable"] for r in results),
        semantic_and_exact=sum(r["exact_speech"] for r in results),
        semantic_and_near=sum(r["temporal_speech"] for r in results),
        time_only=len(temporal),
    )
    return dict(clip=name, counts=counts, selected=list(ids), extras=extras, references=results)


async def run(*, online: bool) -> None:
    prepare(INPUTS)
    labels = frozen()
    manifest = json.loads(INPUTS.read_bytes(), object_pairs_hook=unique_fields)
    fresh = cached = 0
    trials: list[Row] = []
    for model in (None, MODEL, LARGE_MODEL):
        for mode in MODES:
            if model is None and mode == "all":
                continue
            cases: list[Row] = []
            total: Counter[str] = Counter()
            for name in DEV:
                text, valid = encode(recording(name), mode)
                fixed = manifest["clips"][name]["modes"][mode]
                if fixed["prompt"] != sha(text) or fixed["eligible"] != list(valid):
                    raise ValueError("word enrollment changed")
                trace = None
                status = "ok"
                ids = tuple(valid)
                rejected: list[int] = []
                if model:
                    receipt, reused = await one(model, "anchors", text, (), online=online)
                    trace = safe(receipt)
                    fresh += int(not reused)
                    cached += int(reused)
                    status = receipt.status
                    ids = ()
                    if status == "ok":
                        verify_turn(receipt.turn, sha(text), ())
                        if receipt.raw is None:
                            raise ValueError("missing output")
                        ids = parse(receipt.raw)
                        if any(i not in valid for i in ids):
                            rejected = list(ids)
                            ids = ()
                            status = "invalid_reference"
                outcome = evaluate(name, labels[name], valid, ids)
                outcome.update(status=status, rejected=rejected, trace=trace)
                total.update(outcome["counts"])
                total["failures"] += status != "ok"
                cases.append(outcome)
            print(model or "all lexical anchors", mode, dict(total), flush=True)
            trials.append(dict(model=model, mode=mode, cases=cases, counts=dict(total)))
    if fresh + cached != len(MODES) * len(DEV) * 2:
        raise ValueError("incomplete study")
    print("fresh", fresh, "cached", cached)
    once(OUTPUT, json.dumps(dict(manifest=digest(INPUTS), trials=trials), indent=2) + "\n")


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["prepare"]:
        prepare(INPUTS)
    elif sys.argv[1:] in (["run"], ["verify"]):
        if not INPUTS.is_file():
            raise SystemExit("freeze the inputs first")
        asyncio.run(run(online=sys.argv[1] == "run"))
    else:
        raise SystemExit("use prepare, run or verify")
