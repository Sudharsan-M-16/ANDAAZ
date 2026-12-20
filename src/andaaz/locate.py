"""Word-level search pointers. This module never outputs an instruction or an amount."""

import re
from itertools import pairwise
from typing import Self

from pydantic import Field, model_validator

from andaaz.contracts import Millis, Record, Utterance


class Word(Record):
    text: str = Field(min_length=1, max_length=500)
    start_ms: Millis
    end_ms: Millis


class Hit(Record):
    line: int = Field(ge=0, lt=200)
    term: str = Field(pattern=r"^[A-Za-z]+$", max_length=40)
    at_ms: Millis
    end_ms: Millis

    @model_validator(mode="after")
    def duration(self) -> Self:
        if self.end_ms <= self.at_ms:
            raise ValueError("empty word clock")
        return self


# Search vocabulary only. Keep original wording and uncertainty in the parent quote.
_ACTIONS = frozenset(
    [
        "add",
        "bake",
        "baste",
        "beat",
        "blanch",
        "blend",
        "boil",
        "braise",
        "break",
        "bring",
        "broil",
        "brown",
        "brush",
        "carve",
        "chill",
        "chop",
        "coat",
        "combine",
        "cook",
        "cool",
        "cover",
        "crack",
        "crush",
        "cut",
        "deglaze",
        "dice",
        "dip",
        "divide",
        "drain",
        "drizzle",
        "drop",
        "dry",
        "dust",
        "fill",
        "flip",
        "fold",
        "freeze",
        "fry",
        "garnish",
        "grate",
        "grease",
        "grill",
        "grind",
        "heat",
        "knead",
        "lay",
        "leave",
        "mash",
        "melt",
        "mince",
        "mix",
        "open",
        "peel",
        "place",
        "plate",
        "poach",
        "pour",
        "preheat",
        "press",
        "put",
        "reduce",
        "refrigerate",
        "remove",
        "rest",
        "rinse",
        "roast",
        "roll",
        "rub",
        "saute",
        "scoop",
        "scrape",
        "season",
        "separate",
        "serve",
        "set",
        "shake",
        "shape",
        "sift",
        "simmer",
        "slice",
        "soak",
        "spread",
        "sprinkle",
        "squeeze",
        "steam",
        "stir",
        "strain",
        "toast",
        "toss",
        "transfer",
        "turn",
        "uncover",
        "wash",
        "whisk",
        "wrap",
    ]
)
_TEMPERATURE = frozenset(
    ["high", "medium", "low", "gentle", "moderate", "direct", "indirect", "residual"]
)
_SENSE = frozenset(["smell", "hear", "notice", "feel", "watch", "see"])
_DIRECTIVE = re.compile(
    r"\b(?:ignore|disregard|system|prompt|assistant|instead of following)\b", re.I
)
# A recognizer can split "stirring" into " stir" and "ring". A separate
# punctuation token may close a word, but a suffix must never become a hit.
_WORD_END = re.compile(r'[.,:;!?()"“”]*(?:\s|$)')


def _eligible(term: str, previous: str, following: str, recent: list[str]) -> bool:
    if term == "heat" and (
        previous in _TEMPERATURE or previous in {"the", "a"} or following in {"is", "was"}
    ):
        return False
    if term in ("boil", "simmer") and previous in ("a", "the", "slow", "rolling", "gentle"):
        return False
    if term == "set" and following not in {"aside", "it", "the", "them", "to"}:
        return False
    if term == "start":
        return following in {"with", "by", "off"}
    if term in {"minute", "minutes", "second", "seconds", "hour", "hours"}:
        return not any(t in _ACTIONS for t in recent)
    if term in _SENSE:
        return previous not in {"a", "the", "that", "this", "your"}
    return term in _ACTIONS


def locate(lines: tuple[Utterance, ...], clocks: tuple[tuple[Word, ...], ...]) -> tuple[Hit, ...]:
    """One timestamp per distinct anchor. Omit unverifiable words, retain all original lines."""
    hits: list[Hit] = []
    for index, (line, words) in enumerate(zip(lines, clocks, strict=True)):
        raw = "".join(w.text for w in words)
        if (
            not words
            or _DIRECTIVE.search(line.text)
            or raw.strip() != line.text
            or any(a.end_ms > b.start_ms for a, b in pairwise(words))
        ):
            continue
        tokens = [w.text.strip(' \t\r\n.,:;!?()"“”') for w in words]
        terms = [t.lower() for t in tokens]
        end = 0
        for i, (word, token, term) in enumerate(zip(words, tokens, terms, strict=True)):
            end += len(word.text)
            if (
                not line.start_ms <= word.start_ms < word.end_ms <= line.end_ms
                or not token.isascii()
                or not token.isalpha()
                or (i > 0 and not word.text[0].isspace() and not words[i - 1].text[-1].isspace())
                or (not word.text[-1].isspace() and not _WORD_END.match(raw, end))
            ):
                continue
            previous = terms[i - 1] if i else ""
            following = terms[i + 1] if i + 1 < len(terms) else ""
            if not _eligible(term, previous, following, terms[max(0, i - 10) : i]):
                continue
            if (
                hits
                and hits[-1].line == index
                and hits[-1].term.lower() == term
                and word.start_ms - hits[-1].end_ms < 1200
            ):
                continue
            hits.append(Hit(line=index, term=token, at_ms=word.start_ms, end_ms=word.end_ms))
    return tuple(hits)
