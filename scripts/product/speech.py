"""Profile literal speech access and candidate sampling separately from visual inference."""

import json
import re
import resource
import subprocess
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise
from time import perf_counter_ns
from typing import Any, cast

import numpy as np
from scripts.rc2.media import BASE, DEV, DOCS, fixed, once, references
from scripts.rc2.profile import Decode, recording

from andaaz.contracts import Utterance
from andaaz.evidence import MAX_CUES
from andaaz.inputs import digest
from andaaz.locate import Hit, Word, locate
from andaaz.media import VIDEO, decoded_times
from andaaz.proof import sha
from andaaz.scoring import SLACK, Annotation, error_ms, match

from .vision import PUBLIC

Row = dict[str, Any]
NUMBERS = {
    w: str(i)
    for i, w in enumerate(
        (
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
        )
    )
}


def tokens(text: str) -> list[str]:
    return re.findall(r"\d+(?:[./]\d+)*|[^\W\d_]+(?:['\u2019][^\W\d_]+)*", text.casefold())


def contains(text: list[str], target: list[str], *, digits: bool = False) -> bool:
    if digits:
        text = [NUMBERS.get(w, w) for w in text]
        target = [NUMBERS.get(w, w) for w in target]
    return bool(target) and any(
        text[j : j + len(target)] == target for j in range(len(text) - len(target) + 1)
    )


def speech(
    raw: Decode, refs: tuple[Annotation, ...]
) -> tuple[Row, tuple[Hit, ...], tuple[Utterance, ...]]:
    lines = tuple(
        Utterance(start_ms=round(s.start * 1000), end_ms=round(s.end * 1000), text=s.text.strip())
        for s in raw.segments
    )
    clocks = tuple(
        tuple(Word.model_validate(w.model_dump()) for w in s.words) for s in raw.segments
    )
    hits = locate(lines, clocks)
    counts: Counter[str] = Counter()
    counts["lines"] = len(lines)
    counts["words"] = sum(map(len, clocks))
    counts["unusable_words"] = sum(
        not s.start_ms <= w.start_ms < w.end_ms <= s.end_ms
        for s, group in zip(lines, clocks, strict=True)
        for w in group
    )
    counts["long_segments"] = sum(u.end_ms - u.start_ms > 12000 for u in lines)
    counts["hits"] = len(hits)
    counts["hits_long"] = sum(lines[h.line].end_ms - lines[h.line].start_ms > 12000 for h in hits)
    rows: list[Row] = []
    for i, r in enumerate(refs):
        heard = tokens(
            "".join(
                w.text
                for group in clocks
                for w in group
                if r.start - SLACK < w.end_ms and w.start_ms < r.end + SLACK
            )
        )
        want = tokens(r.quote)
        common = sum((Counter(heard) & Counter(want)).values())
        literal = sum(contains(heard, tokens(m)) for m in r.measures)
        equiv = sum(contains(heard, tokens(m), digits=True) for m in r.measures)
        fields = dict(
            quote_tokens=len(want),
            overlap=common,
            full_match=int(contains(heard, want)),
            measures=len(r.measures),
            literal=literal,
            digit_equivalent=equiv,
        )
        counts.update(fields)
        rows.append(dict(reference=i, **fields))
    return dict(counts=dict(counts), cases=rows), hits, lines


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    term: str


def pointers(
    hits: tuple[Hit, ...], lines: tuple[Utterance, ...], length: int, *, parents: bool = False
) -> tuple[Span, ...]:
    spans: list[Span] = []
    for i, h in enumerate(hits):
        if parents:
            parent = lines[h.line]
            spans.append(Span(parent.start_ms, parent.end_ms, h.term))
        else:
            following = hits[i + 1].at_ms if i + 1 < len(hits) else length
            end = min(length, max(h.end_ms, h.at_ms + 500, min(following, h.at_ms + 4000)))
            spans.append(Span(h.at_ms, end, h.term))
    return tuple(spans)


def pairing(refs: tuple[Annotation, ...], spans: tuple[Span, ...]) -> dict[int, int]:
    # The frozen matcher reads only start and end. Supply real timing spans, no fake predictions.
    fn = cast(Callable[[tuple[Annotation, ...], tuple[Span, ...]], dict[int, int]], match)
    return fn(refs, spans)


def evaluate(refs: tuple[Annotation, ...], spans: tuple[Span, ...]) -> Row:
    pairs = pairing(refs, spans)
    output: list[Row] = []
    for i, r in enumerate(refs):
        j = pairs.get(i)
        hit = spans[j] if j is not None else None
        output.append(
            dict(
                reference=i,
                hit=j,
                term_in_reference=hit is not None and hit.term.casefold() in tokens(r.quote),
                visible=bool(r.targets),
                unknown=r.unknown,
            )
        )
    return dict(
        counts=dict(
            references=len(refs),
            hits=len(spans),
            temporal=len(pairs),
            literal=sum(x["term_in_reference"] for x in output),
            misses=len(refs) - len(pairs),
            unmatched=len(spans) - len(pairs),
        ),
        pointers=[
            dict(
                start=h.start, end=h.end, term_sha256=sha(h.term), unmatched=j not in pairs.values()
            )
            for j, h in enumerate(spans)
        ],
        cases=output,
    )


def motion(name: str, length: int) -> dict[int, int]:
    src = BASE / name / VIDEO
    if src.is_symlink() or digest(src) != fixed(name).identity.video:
        raise ValueError("unexpected development video")
    timeline = decoded_times(src, length)
    # Read presentation order from a verified 24 fps source, every third decoded frame.
    times = sorted(t for t in timeline if t % 125 == 0)
    stream = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-threads",
            "2",
            "-protocol_whitelist",
            "file",
            "-i",
            str(src.resolve()),
            "-map",
            "0:v:0",
            "-vf",
            r"select=not(mod(n\,3)),scale=64:36:flags=area,format=gray",
            "-fps_mode",
            "passthrough",
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        timeout=90,
    )
    if len(stream) != len(times) * 64 * 36 or any(b - a != 125 for a, b in pairwise(times)):
        raise ValueError("incomplete temporal features")
    gray = np.frombuffer(stream, dtype=np.uint8).reshape(len(times), 64 * 36).astype(np.int16)
    changes = np.abs(np.diff(gray, axis=0)).sum(axis=1)
    return {t: (0 if i == 0 else int(changes[i - 1])) for i, t in enumerate(times)}


def sample(
    span: Span, features: dict[int, int], n: int, *, wide: bool, adaptive: bool
) -> tuple[int, ...]:
    low, high = (span.start - 1000, span.end + 2000) if wide else (span.start, span.end)
    ticks = [t for t in features if low <= t < high]
    chosen: list[int] = []
    for j in range(n):
        group = ticks[j * len(ticks) // n : (j + 1) * len(ticks) // n]
        if not group:
            continue
        # Prefer a distinct local change in each bin. Center distance and PTS break ties.
        chosen.append(
            min(
                group,
                key=lambda t: (
                    -features[t] if adaptive else 0,
                    abs(2 * t - group[0] - group[-1]),
                    t,
                ),
            )
        )
    return tuple(chosen)


def coverage(
    refs: tuple[Annotation, ...],
    spans: tuple[Span, ...],
    features: dict[int, int],
    original: tuple[tuple[int, ...], ...] | None = None,
) -> Row:
    result: Row = {}
    pairs = pairing(refs, spans)
    grids = dict(
        inside=(3, False, False),
        wide=(3, True, False),
        motion=(3, True, True),
        wide6=(6, True, False),
        motion6=(6, True, True),
    )
    if original is not None:
        grids["original"] = (3, False, False)
    for grid, (n, wide, adaptive) in grids.items():
        samples = (
            original
            if grid == "original" and original is not None
            else tuple(sample(s, features, n, wide=wide, adaptive=adaptive) for s in spans)
        )
        if any(
            len(q) != n or tuple(sorted(set(q))) != q or any(t not in features for t in q)
            for q in samples
        ):
            raise ValueError("candidate count, order, or PTS")
        rows: list[Row] = []
        counts: Counter[str] = Counter()
        for i, r in enumerate(refs):
            j = pairs.get(i)
            candidate = samples[j] if j is not None else ()
            delta = min((error_ms(t, r) for t in candidate), default=None) if r.targets else None
            strict = j is not None and (
                original is not None or spans[j].term.casefold() in tokens(r.quote)
            )
            rows.append(dict(reference=i, hit=j, visible=bool(r.targets), error_ms=delta))
            counts.update(
                visible=int(bool(r.targets)),
                matched_visible=int(bool(r.targets) and j is not None),
                exact=int(delta == 0),
                within=int(delta is not None and delta <= SLACK),
                literal_exact=int(strict and delta == 0),
            )
        result[grid] = dict(counts=dict(counts), candidates=samples, cases=rows)
    return result


def study() -> Row:
    raw_trial = json.loads((DOCS / "trial-results.json").read_bytes())
    pooled: dict[str, Counter[str]] = {}
    items: Row = {}
    for name in DEV:
        raw = recording(name)
        refs = references(name).rows
        start = perf_counter_ns()
        voice, hits, lines = speech(raw, refs)
        spans = pointers(hits, lines, raw.length_ms)
        index_ms = (perf_counter_ns() - start) / 1e6
        arm: Row = {
            "speech": voice,
            "segment": evaluate(refs, pointers(hits, lines, raw.length_ms, parents=True)),
            "nine": evaluate(refs, spans[:MAX_CUES]),
            "word": evaluate(refs, spans),
        }
        original = sorted(
            (r for r in raw_trial[name]["cases"] if r["prediction"] is not None),
            key=lambda x: x["prediction"],
        )
        protected = tuple(Span(r["asr_ms"][0], r["asr_ms"][1], "") for r in original)
        if pairing(refs, protected) != {r["reference"]: r["prediction"] for r in original}:
            raise ValueError("baseline timing displaced")
        t = perf_counter_ns()
        movement = motion(name, raw.length_ms)
        print(
            f"{name} {len(movement)} verified frames. Speech diagnostics and lookup {index_ms:.2f} ms. Decode and difference {(perf_counter_ns() - t) / 1e6:.0f} ms.",
            flush=True,
        )
        for key, x in coverage(refs, spans, movement).items():
            arm[f"index_{key}"] = x
        for key, x in coverage(
            refs, protected, movement, tuple(tuple(r["candidates_ms"]) for r in original)
        ).items():
            arm[f"protected_{key}"] = x
        items[name] = arm
        for method, record in arm.items():
            pooled.setdefault(method, Counter()).update(record["counts"])
    return dict(
        origin="provisional-ai", pooled={k: dict(v) for k, v in pooled.items()}, recordings=items
    )


if __name__ == "__main__":
    report = study()
    for method, totals in report["pooled"].items():
        print(method, totals)
    print(
        f"Python peak RSS KiB {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}, highest child RSS KiB {resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}"
    )
    once(PUBLIC / "retrieval.json", json.dumps(report, indent=2, allow_nan=False) + "\n")
