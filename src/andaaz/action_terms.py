"""Exact Indic and romanized navigation vocabulary shared with the private reader."""

import json
import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path

from andaaz.cache import fingerprint
from andaaz.discovery import Clocks, Event, Lines, indexed, word_spans


def normalize(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower().replace("\u200c", "").replace("\u200d", "")


def vocabulary() -> dict[tuple[str, ...], str]:
    data: dict[str, list[str]] = json.loads(
        Path(__file__).with_name("culinary_terms.json").read_bytes()
    )
    names: dict[tuple[str, ...], str] = {}
    for concept, terms in data.items():
        for term in terms:
            key = tuple(normalize(term).split())
            if not key or key in names:
                raise ValueError("ambiguous action term")
            names[key] = concept
    return names


ACTIONS = vocabulary()
BINDING = fingerprint(sorted(ACTIONS.items()))
STARTS = frozenset(item[0] for item in ACTIONS)
FILLER = ' \t\n\r.,:;!?()"“”।'


# A clock bound to half of a word is insufficient. A multiword name may use
# the time of its first word only when its entire original context is present.
def mentions(lines: Lines, clocks: Clocks) -> Iterator[Event]:
    offset = 0
    for n, (line, words) in enumerate(zip(lines, clocks, strict=True)):
        if indexed(line, words):
            text = line.text
            for i, (w, (left, _)) in enumerate(zip(words, word_spans(words), strict=True)):
                if not line.start_ms <= w.start_ms < w.end_ms <= line.end_ms:
                    continue
                term = w.text.strip(FILLER)
                token = normalize(term)
                if token not in STARTS:
                    continue
                start = left + len(w.text) - len(w.text.lstrip(FILLER))
                end = start + len(term)
                if (start > 0 and text[start - 1] not in FILLER) or (
                    end < len(text) and text[end] not in FILLER
                ):
                    continue
                if (token,) not in ACTIONS:
                    suffix = normalize(text[end:])
                    if not any(
                        name[0] == token
                        and re.match(
                            r"^\s+" + re.escape(" ".join(name[1:])) + r"(?=$|[\s.,:;!?।])", suffix
                        )
                        for name in ACTIONS
                        if len(name) > 1
                    ):
                        continue
                if text[start:end] != term:
                    raise ValueError("action reference mismatch")
                yield Event(
                    word=offset + i,
                    line=n,
                    term=term,
                    begin=start,
                    finish=end,
                    at_ms=w.start_ms,
                    end_ms=w.end_ms,
                    qualified=True,
                )
        offset += len(words)
