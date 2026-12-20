"""Transcript-wide navigation. A mention always refers to the complete original utterance."""

import re
from collections.abc import Iterator
from itertools import pairwise
from typing import Literal, Self

from pydantic import Field, model_validator

from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Millis, Record, Utterance
from andaaz.evidence import MAX_CUES, UNSAFE_CONTEXT
from andaaz.locate import Word, locate

type Lines = tuple[Utterance, ...]
type Clocks = tuple[tuple[Word, ...], ...]

_BOUNDARY = re.compile(r"[,.;:!?]|\b(?:and|or|then|now|but|next|not|never|don't)\b", re.I)
_CAUTION = re.compile(
    r"\b(?:not|never|no|avoid|skip|without|\w+n['\u2019]t|perhaps|optional)\b", re.I
)


class Event(Record):
    """Original code-point range and verified word clock. Never a generated instruction."""

    line: int = Field(ge=0, lt=200)
    word: int = Field(ge=0, lt=100_000)
    begin: int = Field(ge=0, lt=500)
    finish: int = Field(gt=0, le=500)
    term: str = Field(min_length=1, max_length=80)
    at_ms: Millis
    end_ms: Millis
    qualified: bool

    @model_validator(mode="after")
    def extent(self) -> Self:
        if self.finish - self.begin != len(self.term) or self.end_ms <= self.at_ms:
            raise ValueError("invalid operation extent")
        return self


class Discovery(Record):
    version: Literal["speech-events-1"] = "speech-events-1"
    input_sha256: Digest
    events: tuple[Event, ...] = Field(max_length=100_000)
    unindexed: tuple[int, ...] = Field(max_length=200)

    def verify(self, lines: Lines, clocks: Clocks) -> None:
        if discover(lines, clocks) != self:
            raise ValueError("unbound discovery index")

    def pages(self) -> tuple[tuple[Event, ...], ...]:
        return tuple(self.events[i : i + MAX_CUES] for i in range(0, len(self.events), MAX_CUES))


def validate(lines: Lines, clocks: Clocks) -> None:
    if (
        len(lines) != len(clocks)
        or len(lines) > 200
        or any(len(words) > 500 or sum(len(w.text) for w in words) > 1024 for words in clocks)
        or any(a.end_ms > b.start_ms for a, b in pairwise(lines))
    ):
        raise ValueError("invalid transcript extent")


def indexed(line: Utterance, words: tuple[Word, ...]) -> bool:
    return (
        bool(words)
        and "".join(w.text for w in words).strip() == line.text
        # A word can straddle the ASR boundary. locate rejects just that word.
        and all(w.start_ms <= w.end_ms for w in words)
        and all(a.end_ms <= b.start_ms for a, b in pairwise(words))
    )


def word_spans(words: tuple[Word, ...]) -> Iterator[tuple[int, int]]:
    """Offsets account for recognizer whitespace and detached punctuation."""
    raw = "".join(w.text for w in words)
    cursor = len(raw.lstrip()) - len(raw)
    for word in words:
        left = cursor
        cursor += len(word.text)
        yield left, cursor


def mentions(lines: Lines, clocks: Clocks) -> tuple[Event, ...]:
    validate(lines, clocks)
    hits = {(h.line, h.at_ms, h.end_ms): h.term for h in locate(lines, clocks)}
    events: list[Event] = []
    offset = 0
    for j, (line, words) in enumerate(zip(lines, clocks, strict=True)):
        if indexed(line, words):
            caution = bool(UNSAFE_CONTEXT.search(line.text) or _CAUTION.search(line.text))
            for i, (w, (left, right)) in enumerate(zip(words, word_spans(words), strict=True)):
                term = hits.get((j, w.start_ms, w.end_ms))
                if term is None:
                    continue
                start = line.text.index(term, max(left, 0), right)
                events.append(
                    Event(
                        word=offset + i,
                        line=j,
                        term=term,
                        begin=start,
                        finish=start + len(term),
                        at_ms=w.start_ms,
                        end_ms=w.end_ms,
                        qualified=caution,
                    )
                )
        offset += len(words)
    return tuple(events)


def discover(lines: Lines, clocks: Clocks) -> Discovery:
    anchors = mentions(lines, clocks)
    words = [w.text.strip() for segment in clocks for w in segment]
    selected: list[Event] = []
    previous: Event | None = None
    for anchor in anchors:
        if previous is None or _BOUNDARY.search(" ".join(words[previous.word : anchor.word])):
            selected.append(anchor)
        previous = anchor
    return Discovery(
        input_sha256=fingerprint(
            [s.model_dump() for s in lines],
            [[w.model_dump() for w in words] for words in clocks],
        ),
        events=tuple(selected),
        unindexed=tuple(
            j
            for j, (line, group) in enumerate(zip(lines, clocks, strict=True))
            if not indexed(line, group)
        ),
    )
