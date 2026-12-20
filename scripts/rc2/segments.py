"""Ablate sentence and action boundaries while retaining the original ASR clock."""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise
from typing import Literal

from andaaz.contracts import Spoken, Transcript, Utterance
from andaaz.evidence import (
    MAX_CUES,
    UNSAFE_CONTEXT,
    amounts,
    detect,
    sample_times,
)

from .live import Request
from .profile import Decode, Word

Mode = Literal[
    "rc1", "long", "sentence", "action", "rescue", "expanded", "guarded", "joined", "protected"
]
Grid = Literal["rc1", "center", "edges"]
# Only introduce a boundary before an operation, never at an arbitrary conjunction.
_ACTION = (
    r"(?:add|pour|fry|stir|mix|boil|cover|cook|fold|heat|toss|peel|remove|put|"
    r"strain|drain|transfer|turn|whisk|sprinkle|simmer|blend|serve|set aside|"
    r"leave to simmer|start (?:off )?with|let it (?:simmer|cook|rest))\b"
)
_LEAD = (
    r"(?:(?:and|so|now|first|next|then|finally|okay)[, ]+)*"
    r"(?:(?:we|you)(?:['\u2019]re)?\s+)?"
    r"(?:(?:just\s+)?(?:can|ready to|want to|going to|need to)\s+)?"
    r"(?:(?:lightly|gently|slowly|carefully)\s+)?"
)
_OPERATION = re.compile(_LEAD + _ACTION, re.I)
_END = re.compile(r'[.!?]["\u2019\u201d)]?$')
# Superset of the frozen negative-context guard. Do not modify RC1's detector.
_NEGATED = re.compile(
    r"\b(?:not|never|no|avoid|skip|without|\w+n['\u2019]t|neither|nor|except|instead of)\b", re.I
)
_STEP = re.compile(r"^(?:this|that|it) (?:will |should )?take[s]?\s+", re.I)


def blocked(line: Utterance) -> bool:
    return bool(_NEGATED.search(line.text) or UNSAFE_CONTEXT.search(line.text))


def literals(text: str) -> tuple[str, ...]:
    return tuple(a.quote for a in amounts(text) if isinstance(a, Spoken))


def split(line: Utterance, words: tuple[Word, ...], *, actions: bool) -> tuple[Utterance, ...]:
    """Only partition source text at verified boundaries. Preserve every part."""
    if (
        not words
        or blocked(line)
        or "".join(w.text for w in words).strip() != line.text
        or any(not line.start_ms <= w.start_ms < w.end_ms <= line.end_ms for w in words)
        or any(a.end_ms > b.start_ms for a, b in pairwise(words))
    ):
        return (line,)
    points = [0]
    for i in range(1, len(words)):
        before, after = words[i - 1], words[i]
        if not after.text[:1].isspace():
            continue
        if _END.search(before.text):
            points.append(i)
        elif actions:
            continuation = "".join(w.text for w in words[i : i + 10]).strip()
            starts = after.text.strip().lower()
            conjunction = starts in {"then", "and", "next", "now"}
            pause = after.start_ms - before.end_ms
            marked_pause = before.text.endswith((";", ",")) and pause >= 250
            operation = bool(_OPERATION.match(continuation))
            if before.text.strip().casefold() != "and" and (
                (conjunction and operation)
                or (marked_pause and (operation or continuation.lower().startswith("and to ")))
            ):
                points.append(i)
    pieces: list[Utterance] = []
    left = 0
    for stop in [*points[1:], len(words)]:
        # Never isolate a subsecond fragment to get past a duration guard.
        if stop < len(words) and (
            words[stop - 1].end_ms - words[left].start_ms < 1000
            or words[-1].end_ms - words[stop].start_ms < 1000
        ):
            continue
        text = "".join(w.text for w in words[left:stop]).strip()
        if not text:
            return (line,)
        pieces.append(
            Utterance(text=text, start_ms=words[left].start_ms, end_ms=words[stop - 1].end_ms)
        )
        left = stop
    if (
        len(pieces) < 2
        or " ".join(p.text for p in pieces) != line.text
        or any(p.end_ms - p.start_ms < 1000 for p in pieces)
        or tuple(phrase for p in pieces for phrase in literals(p.text)) != literals(line.text)
    ):
        return (line,)
    return tuple(pieces)


def grouping(raw: Decode, original: Transcript) -> Iterator[tuple[Word, ...]]:
    pos = 0
    for line in original.utterances:
        group: list[Word] = []
        while pos < len(raw.segments) and round(raw.segments[pos].end * 1000) <= line.end_ms:
            group.extend(raw.segments[pos].words)
            pos += 1
        yield tuple(group)


@dataclass(frozen=True)
class Piece:
    line: Utterance
    parent: int
    left: int
    right: int


Span = tuple[int, int, int]


def origin(p: Piece, parents: tuple[Utterance, ...]) -> tuple[Span, ...]:
    """Map a slice of the joined words back to exact half-open parent offsets."""
    if not 0 <= p.parent < len(parents) or not 0 <= p.left < len(parents[p.parent].text):
        raise ValueError("invalid span start")
    spans: list[Span] = []
    offset = 0
    for index in range(p.parent, len(parents)):
        text = parents[index].text
        right = min(p.right - offset, len(text))
        left = p.left if index == p.parent else 0
        if left >= right:
            raise ValueError("invalid span end")
        spans.append((index, left, right))
        offset += len(text)
        if offset >= p.right:
            break
        offset += 1
    if (
        offset < p.right
        or " ".join(parents[i].text[start:stop] for i, start, stop in spans) != p.line.text
        or not parents[p.parent].start_ms
        <= p.line.start_ms
        < p.line.end_ms
        <= parents[spans[-1][0]].end_ms
    ):
        raise ValueError("unverified span")
    return tuple(spans)


_INCOMPLETE = re.compile(
    r"\b(?:for (?:an?|the)|and (?:we|you)|into (?:an?|the)|of (?:an?|the)|to the|for|into|with)$",
    re.I,
)
_EXPLANATION = re.compile(
    r"^(?:i|we) (?:(?:usually|normally|typically) )?(?:use|used|prefer)\b", re.I
)


def attached(
    parts: tuple[Piece, ...], parents: tuple[Utterance, ...], locked: frozenset[int] = frozenset()
) -> tuple[Piece, ...]:
    result: list[Piece] = []
    for p in parts:
        if result:
            last = result[-1]
            before = last.line
            left = re.findall(r"\b[a-z]{4,}\b", before.text.lower())
            right = re.findall(r"\b[a-z]{4,}\b", p.line.text.lower())
            clarifies = bool(
                _EXPLANATION.match(p.line.text) and left and right and left[-1] == right[-1]
            )
            trailing = bool(_INCOMPLETE.search(before.text))
            adjacent = (p.parent == last.parent and p.left == last.right + 1) or (
                p.parent == last.parent + 1
                and last.right == len(parents[last.parent].text)
                and p.left == 0
            )
            text = before.text + " " + p.line.text
            if (
                adjacent
                and p.parent not in locked
                and last.parent not in locked
                and (clarifies or trailing)
                and not blocked(parents[last.parent])
                and not blocked(parents[p.parent])
                and 0 <= p.line.start_ms - before.end_ms < 1000
                and p.line.end_ms - before.start_ms <= 12000
                and len(text) <= 500
                and literals(text) == literals(before.text) + literals(p.line.text)
            ):
                joined = Utterance(text=text, start_ms=before.start_ms, end_ms=p.line.end_ms)
                combined = Piece(joined, last.parent, last.left, last.left + len(text))
                origin(combined, parents)
                result[-1] = combined
                continue
        result.append(p)
    return tuple(result)


def pieces(raw: Decode, mode: Mode) -> tuple[Piece, ...]:
    original = raw.baseline()
    kept = {s.utterance_index for s in detect(original)}
    parts: list[Piece] = []
    for i, (line, words) in enumerate(
        zip(original.utterances, grouping(raw, original), strict=True)
    ):
        children = (line,)
        if (
            mode in {"sentence", "action", "expanded", "joined"}
            or (mode == "long" and line.end_ms - line.start_ms > 12000)
            or (mode in {"rescue", "guarded", "protected"} and i not in kept)
        ):
            children = split(
                line,
                words,
                actions=mode in {"action", "rescue", "expanded", "guarded", "joined", "protected"},
            )
        offset = 0
        for child in children:
            left = line.text.index(child.text, offset)
            offset = left + len(child.text)
            parts.append(Piece(child, i, left, offset))
    if len(parts) > 200:
        return tuple(
            Piece(line, i, 0, len(line.text)) for i, line in enumerate(original.utterances)
        )
    if mode == "protected":
        return attached(tuple(parts), original.utterances, frozenset(kept))
    if mode in {"guarded", "joined"}:
        return attached(tuple(parts), original.utterances)
    return tuple(parts)


def choose(raw: Decode, mode: Mode) -> tuple[tuple[Piece, ...], int]:
    original = raw.baseline()
    parts = pieces(raw, mode)
    transcript = Transcript(
        provenance=original.provenance,
        source_sha256=original.source_sha256,
        utterances=tuple(p.line for p in parts),
    )
    eligible = {step.utterance_index for step in detect(transcript)}
    # Check one line at a time to count overflow even when a new action precedes an old one.
    if len(eligible) == MAX_CUES:
        for j in range(max(eligible) + 1, len(parts)):
            if detect(
                Transcript(
                    provenance=original.provenance,
                    source_sha256=original.source_sha256,
                    utterances=(parts[j].line,),
                )
            ):
                eligible.add(j)
    if mode in {"rescue", "expanded", "guarded", "joined", "protected"}:
        for j, p in enumerate(parts):
            text = p.line.text
            if (
                1000 <= p.line.end_ms - p.line.start_ms <= 12000
                and not blocked(p.line)
                and (_OPERATION.match(text) or (_STEP.match(text) and literals(text)))
            ):
                eligible.add(j)
    if mode in {"guarded", "joined"}:
        eligible = {j for j in eligible if not _INCOMPLETE.search(parts[j].line.text)}
    if mode == "protected":
        retained = {s.utterance_index for s in detect(original)}
        eligible = {
            j
            for j in eligible
            if parts[j].parent in retained
            or (not _INCOMPLETE.search(parts[j].line.text) and not blocked(parts[j].line))
        }
    ordered = sorted(eligible)
    if mode in {"rescue", "guarded", "protected"}:
        # Give the previously retained cues first claim on the same nine slots.
        protected = {x.utterance_index for x in detect(original)}
        ordered.sort(
            key=lambda j: (
                parts[j].parent not in protected,
                mode in {"guarded", "protected"} and bool(_STEP.match(parts[j].line.text)),
            )
        )
    return tuple(parts[j] for j in sorted(ordered[:MAX_CUES])), max(0, len(ordered) - MAX_CUES)


def request(line: Utterance, grid: Grid) -> Request:
    if grid == "rc1":
        a, b, c = sample_times(line, 0)
        return Request(line=line, times=(a[1], b[1], c[1]))
    first = (line.start_ms + 124) // 125 * 125
    last = (line.end_ms - 1) // 125 * 125
    mid = (line.start_ms + line.end_ms + 124) // 250 * 125
    if grid == "edges":
        return Request(line=line, times=(first, mid, last))
    if grid != "center":
        raise ValueError("unknown grid")
    inset = (last - first + 375) // 750 * 125
    return Request(line=line, times=(first + inset, mid, last - inset))
