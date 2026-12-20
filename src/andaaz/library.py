"""Build immutable playback indexes from already authorized and verified proxy speech."""

from itertools import pairwise
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from andaaz.activity import Activity
from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Millis, Record, Utterance
from andaaz.discovery import Clocks, Lines, indexed, word_spans
from andaaz.locate import Word
from andaaz.observations import Recommendation
from andaaz.operations import Index, build, extend
from andaaz.review import Decision

type Language = Literal["en", "ta", "hi", "ta-en", "und"]
type Text = Annotated[str, Field(pattern=r"\S", max_length=1024)]


class Origin(Record):
    title: Text
    credit: Text
    source: Digest
    proxy: Digest
    offset_ms: Millis
    length_ms: int = Field(ge=30_000, le=180_000)
    language: Language
    kind: Literal["ASR", "DRAFT", "HUMAN", "NOTES"]
    engine: Text | None
    revision: str = Field(pattern=r"^[a-f0-9]{40,64}$")

    @model_validator(mode="after")
    def known_origin(self) -> Self:
        if (self.engine is None) != (self.kind not in ("ASR", "DRAFT")) or len(
            self.revision
        ) not in (40, 64):
            raise ValueError("invalid speech provenance")
        return self


class Anchor(Record):
    """Offsets into the verbatim line, in Unicode code points."""

    begin: int = Field(ge=0, lt=500)
    finish: int = Field(gt=0, le=500)
    at_ms: Millis
    end_ms: Millis


class Quote(Record):
    line: Utterance
    words: tuple[Anchor, ...] = Field(max_length=500)

    @model_validator(mode="after")
    def valid(self) -> Self:
        end = self.line.start_ms
        pos = 0
        for w in self.words:
            if not (
                pos <= w.begin < w.finish <= len(self.line.text)
                and end <= w.at_ms < w.end_ms <= self.line.end_ms
                and self.line.text[w.begin : w.finish].strip()
            ):
                raise ValueError("invalid word reference")
            end, pos = w.end_ms, w.finish
        return self


def quote(line: Utterance, words: tuple[Word, ...]) -> Quote:
    anchors: list[Anchor] = []
    if indexed(line, words):
        for word, (lo, hi) in zip(words, word_spans(words), strict=True):
            if (
                not line.start_ms <= word.start_ms < word.end_ms <= line.end_ms
                or not word.text.strip()
            ):
                continue
            begin = lo + len(word.text) - len(word.text.lstrip())
            finish = hi - len(word.text) + len(word.text.rstrip())
            if line.text[begin:finish] != word.text.strip():
                raise ValueError("word text mismatch")
            anchors.append(
                Anchor(begin=begin, finish=finish, at_ms=word.start_ms, end_ms=word.end_ms)
            )
    return Quote(line=line, words=tuple(anchors))


class Replay(Record):
    line: int = Field(ge=0, lt=200)
    at_ms: Millis
    revision: int = Field(ge=1, le=256)
    checksum: Digest


class Chapter(Record):
    origin: Origin
    speech: Digest
    quotes: tuple[Quote, ...] = Field(min_length=1, max_length=200)
    navigation: Index
    activity: Activity | None = Field(default=None, exclude_if=lambda value: value is None)
    decisions: tuple[Decision, ...] = Field(max_length=9)
    replays: tuple[Replay, ...] = Field(default=(), max_length=200)
    observations: tuple[Recommendation, ...] = Field(
        default=(), max_length=256, exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def check(self) -> Self:
        quotes = self.quotes
        if (
            any(a.line.end_ms > b.line.start_ms for a, b in pairwise(quotes))
            or quotes[-1].line.end_ms > self.origin.length_ms
            or self.navigation.proxy_sha256 != self.origin.proxy
            or fingerprint(self.origin.model_dump(), [q.model_dump() for q in quotes])
            != self.speech
        ):
            raise ValueError("transcript, proxy or clock mismatch")
        for op in self.navigation.items:
            e = op.event
            if e.line >= len(quotes) or op.window.stop_ms > self.origin.length_ms:
                raise ValueError("outside recording")
            q = quotes[e.line]
            if op.context_line is not None and op.context_line != e.line:
                before = quotes[op.context_line]
                if (
                    e.begin != 0
                    or not before.words
                    or not 0 <= e.at_ms - before.words[-1].end_ms <= 500
                    or before.line.text.rstrip().endswith((".", "!", "?", ";", ":"))
                ):
                    raise ValueError("unverified preceding line")
            if (
                q.line.text[e.begin : e.finish] != e.term
                or not any(
                    w.begin <= e.begin
                    and e.finish <= w.finish
                    and (e.at_ms, e.end_ms) == (w.at_ms, w.end_ms)
                    for w in q.words
                )
                or any(t % 125 for t in op.window.times)
                or op.window.outside_line
                != tuple(t for t in op.window.times if not q.line.start_ms <= t < q.line.end_ms)
            ):
                raise ValueError("incorrect operation reference")
        if self.activity:
            self.activity.verify(
                self.navigation, tuple(q.line for q in quotes), self.speech, self.origin.length_ms
            )
        if self.decisions and self.origin.kind != "ASR":
            raise ValueError("unbound owner amount decisions")
        # The answer journal and the playback journal have independent revisions.
        if (
            len({d.cue for d in self.decisions}) != len(self.decisions)
            or len({d.revision for d in self.decisions}) != len(self.decisions)
            or len({d.checksum for d in self.decisions}) != len(self.decisions)
        ):
            raise ValueError("duplicate owner decision")
        seen: set[int] = set()
        for d in self.decisions:
            if d.utterance_index in seen or d.utterance_index >= len(quotes):
                raise ValueError("invalid review reference")
            seen.add(d.utterance_index)
        lines: set[int] = set()
        for point in self.replays:
            if (
                point.line in lines
                or point.line >= len(quotes)
                or point.at_ms >= self.origin.length_ms
                or point.at_ms % 125
            ):
                raise ValueError("invalid owner playback time")
            lines.add(point.line)
        words: set[int] = set()
        edits = (*self.replays, *self.observations)
        if len({p.revision for p in edits}) != len(edits) or len(
            {p.checksum for p in edits}
        ) != len(edits):
            raise ValueError("duplicate playback edit")
        for observation in self.observations:
            if observation.choice.word in words:
                raise ValueError("duplicate owner observation or edit")
            observation.choice.verify(self.speech, self.navigation)
            words.add(observation.choice.word)
        return self


def assemble(
    origin: Origin,
    lines: Lines,
    clocks: Clocks,
    ticks: tuple[int, ...],
    decisions: tuple[Decision, ...] = (),
) -> Chapter:
    index = build(lines, clocks, ticks, origin.length_ms, origin.proxy)
    index = extend(index, lines, clocks, ticks, origin.length_ms)
    quotes = tuple(quote(line, words) for line, words in zip(lines, clocks, strict=True))
    return Chapter(
        origin=origin,
        speech=fingerprint(origin.model_dump(), [q.model_dump() for q in quotes]),
        quotes=quotes,
        navigation=index,
        decisions=decisions,
    )


class Shelf(Record):
    version: Literal["private-books-1", "private-books-2", "private-books-3"] = "private-books-1"
    chapters: tuple[Chapter, ...] = Field(min_length=1, max_length=8)

    @staticmethod
    def format_for(
        chapters: tuple[Chapter, ...],
    ) -> Literal["private-books-1", "private-books-2", "private-books-3"]:
        if any(c.observations for c in chapters):
            return "private-books-3"
        return "private-books-2" if any(c.activity for c in chapters) else "private-books-1"

    @model_validator(mode="after")
    def unique(self) -> Self:
        if self.version != self.format_for(self.chapters):
            raise ValueError("wrong playback version")
        if len({c.origin.source for c in self.chapters}) != len(self.chapters) or len(
            {c.origin.proxy for c in self.chapters}
        ) != len(self.chapters):
            raise ValueError("duplicate recording")
        return self
