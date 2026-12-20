"""Qualified speech mentions and candidate playback. No recipes or visual claims."""

import re
from collections.abc import Iterator
from typing import Literal, Self

from pydantic import Field, model_validator

from andaaz import action_terms
from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Record
from andaaz.discovery import Clocks, Event, Lines, discover, indexed, mentions, word_spans
from andaaz.evidence import UNSAFE_CONTEXT
from andaaz.windows import Window, retrieve

type Scope = Literal["mention", "qualified", "non_use", "completed"]
type Arm = Literal["base", "context", "editorial", "combined"]
ARMS: tuple[Arm, ...] = ("base", "context", "editorial", "combined")
_DONE = frozenset(
    [
        "washed",
        "rinsed",
        "drained",
        "peeled",
        "chopped",
        "diced",
        "sliced",
        "prepared",
        "mixed",
        "marinated",
        "soaked",
        "strained",
        "grated",
        "seasoned",
        "cooled",
        "roasted",
        "baked",
        "blended",
        "crushed",
        "minced",
        "ground",
        "softened",
    ]
)
_COMPLETE = re.compile(
    r"\b(?:now|already|got|finished|been|just|have|has)\b(?:[\w\s'-]{0,48})$", re.I
)
_NON_USE = re.compile(
    r"\b(?:never|avoid|skip|not|no need to|do not(?: need to| have to)?|"
    r"don['\u2019]t(?: need to| have to)?)\s*$",
    re.I,
)
_INJECTION = re.compile(
    r"\b(?:ignore|disregard|system|prompt|assistant|instead of following)\b", re.I
)
_CREDIT = re.compile(r"\b(?:channel|subscribe|cookbook|podcast|website|episode)\b", re.I)
_PROMOTION = re.compile(r"\b(?:anyone|people|those)\s+(?:wanting|looking|trying)\s+to\s*$", re.I)
_EDIT = re.compile(r"^\s+(?:here|there|away|back|to the next)\b", re.I)
_CONTEXT = re.compile(r"\b(?:show|watch|video|camera|film|edit)\b", re.I)
_WORD = re.compile(r"[a-z]+", re.I | re.ASCII)


class Operation(Record):
    event: Event
    scope: Scope
    window: Window
    context_line: int | None = Field(
        default=None, ge=0, lt=200, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def linked(self) -> Self:
        if self.window.word != self.event.word or not (
            self.window.start_ms <= self.event.at_ms < self.window.stop_ms
        ):
            raise ValueError("wrong navigation window")
        if self.scope == "mention" and self.event.qualified:
            raise ValueError("suppressed qualifier")
        if self.context_line is not None and (
            not self.event.qualified
            or self.scope not in ("qualified", "non_use")
            or self.context_line not in (self.event.line, self.event.line - 1)
        ):
            raise ValueError("unbound context")
        return self


class Index(Record):
    version: Literal["operations-1", "operations-2", "operations-3"] = "operations-1"
    binding: Digest
    proxy_sha256: Digest
    items: tuple[Operation, ...] = Field(max_length=3600)
    unindexed: tuple[int, ...] = Field(max_length=200)

    @model_validator(mode="after")
    def linked(self) -> Self:
        if (self.version == "operations-3") != any(i.context_line is not None for i in self.items):
            raise ValueError("mismatched context version")
        return self

    def verify(
        self, lines: Lines, clocks: Clocks, ticks: tuple[int, ...], length: int, proxy: Digest
    ) -> None:
        original = build(lines, clocks, ticks, length, proxy)
        if self.version == "operations-3":
            original = extend(original, lines, clocks, ticks, length)
        if self != original:
            raise ValueError("changed operations or source")


def editorial(event: Event, text: str) -> bool:
    before, after = text[: event.begin], text[event.finish :]
    return (
        bool(_PROMOTION.search(before))
        or (event.term.casefold() == "cut" and bool(_EDIT.match(after) and _CONTEXT.search(after)))
        or (
            event.term.istitle()
            and bool(re.search(r"\b(?:with|by|from|at)\s+$", before, re.I))
            and bool(_CREDIT.search(after))
        )
    )


def _context(
    lines: Lines, clocks: Clocks, *, adjacent: bool = False, restarts: bool = False
) -> Iterator[tuple[Event, Scope]]:
    offset = 0
    for j, (line, words) in enumerate(zip(lines, clocks, strict=True)):
        if indexed(line, words) and not _INJECTION.search(line.text):
            for i, (w, (left, right)) in enumerate(zip(words, word_spans(words), strict=True)):
                if not line.start_ms <= w.start_ms < w.end_ms <= line.end_ms:
                    continue
                token = w.text.strip(' \t\r\n.,:;!?()"')
                if not _WORD.fullmatch(token):
                    continue
                start = line.text.index(token, max(0, left), right)
                end = start + len(token)
                if (start and line.text[start - 1] not in ' \t\r\n("') or (
                    end < len(line.text) and line.text[end] not in ' \t\r\n.,:;!?)"'
                ):
                    continue
                prior = line.text[:start]
                if adjacent:
                    if prior.strip() or not linked_lines(lines, clocks, j):
                        continue
                    prior = lines[j - 1].text + " "
                scope: Scope
                if (
                    token.lower() in {"thicken", "soften", "caramelize", "dissolve", "bubble"}
                    and (adjacent or restarts)
                    and _SUBJECT.search(prior)
                ):
                    scope = "qualified"
                elif restarts:
                    continue
                elif token.lower() == "use" and _NON_USE.search(prior):
                    scope = "non_use"
                elif (
                    token.lower() in _DONE
                    and _COMPLETE.search(prior)
                    and (
                        not line.text[end:].strip()
                        or re.match(
                            r"^(?:[.,;:!?]|\s+(?:and|now|then|so|we|in|it)\b)",
                            line.text[end:],
                            re.I,
                        )
                    )
                ):
                    scope = (
                        "qualified"
                        if adjacent
                        or UNSAFE_CONTEXT.search(line.text)
                        or re.search(
                            r"\b(?:not|no|never|without|\w+n['\u2019]t)\b|[?]", line.text, re.I
                        )
                        else "completed"
                    )
                else:
                    continue
                yield (
                    Event(
                        word=offset + i,
                        line=j,
                        begin=start,
                        finish=end,
                        term=token,
                        at_ms=w.start_ms,
                        end_ms=w.end_ms,
                        qualified=True,
                    ),
                    scope,
                )
        offset += len(words)


def classify(
    lines: Lines, clocks: Clocks, base: tuple[Event, ...], arm: Arm
) -> list[tuple[Event, Scope]]:
    if arm not in ARMS:
        raise ValueError("unknown operation policy")
    result: list[tuple[Event, Scope]] = []
    for e in base:
        if arm in ("editorial", "combined") and editorial(e, lines[e.line].text):
            continue
        result.append((e, "qualified" if e.qualified else "mention"))
    if arm in ("context", "combined"):
        used = {e.word for e in base}
        result.extend((e, scope) for e, scope in _context(lines, clocks) if e.word not in used)
    return sorted(result, key=lambda item: item[0].word)


def build(
    lines: Lines, clocks: Clocks, ticks: tuple[int, ...], length: int, proxy: Digest
) -> Index:
    source = discover(lines, clocks)
    pairs = classify(lines, clocks, source.events, "combined")
    # Earlier evidence plans remain bound to their original actions. Indexing a new
    # mention must not silently shorten a window or change an earlier selection.
    local = retrieve(lines, source.events, ticks, length, "adaptive6")
    plans = {w.word: w for w in local}
    added = tuple(e for e, _ in pairs if e.word not in plans)
    plans.update((w.word, w) for w in retrieve(lines, added, ticks, length, "adaptive6"))
    # Supplemental language matches never displace any earlier proposal.
    extra = tuple(
        e
        for e in action_terms.mentions(lines, clocks)
        if e.word not in plans and not _INJECTION.search(lines[e.line].text)
    )
    if extra:
        plans.update((w.word, w) for w in retrieve(lines, extra, ticks, length, "adaptive6"))
        pairs.extend((e, "qualified") for e in extra)
        pairs.sort(key=lambda x: x[0].word)
    return Index(
        version="operations-2" if extra else "operations-1",
        binding=fingerprint(
            source.input_sha256, length, proxy, "operations-2", action_terms.BINDING
        )
        if extra
        else fingerprint(source.input_sha256, length, proxy, "operations-1"),
        proxy_sha256=proxy,
        items=tuple(Operation(event=e, scope=scope, window=plans[e.word]) for e, scope in pairs),
        unindexed=source.unindexed,
    )


_SUBJECT = re.compile(r"\b(?:you|we|let\s+(?:it|them|this|that))\s+$", re.I)


def linked_lines(lines: Lines, clocks: Clocks, j: int) -> bool:
    """Limit cross-utterance discovery to a short, verified continuation."""
    if not 0 < j < len(lines):
        return False
    previous, current = lines[j - 1], lines[j]
    group = clocks[j - 1]
    return (
        0 <= current.start_ms - previous.end_ms <= 500
        and not previous.text.rstrip().endswith((".", "!", "?", ";", ":"))
        and not _INJECTION.search(previous.text)
        and not _INJECTION.search(current.text)
        and indexed(previous, group)
        and previous.start_ms <= group[-1].start_ms < group[-1].end_ms <= previous.end_ms
        and indexed(current, clocks[j])
        and 0 <= clocks[j][0].start_ms - group[-1].end_ms <= 500
    )


def extend(
    base: Index,
    lines: Lines,
    clocks: Clocks,
    ticks: tuple[int, ...],
    length: int,
    *,
    clauses: bool = True,
    adjacent: bool = True,
) -> Index:
    """Supplement grammatical restarts. Preserve all established clocks and candidate sets."""
    taken = {op.event.word for op in base.items}
    additions: list[tuple[Event, Scope, int]] = []
    for event in mentions(lines, clocks):
        j = event.line
        text = lines[j].text
        if event.word in taken or editorial(event, text) or _INJECTION.search(text):
            continue
        before = text[: event.begin]
        context = j
        if not before.strip() and adjacent and linked_lines(lines, clocks, j):
            context = j - 1
            before = lines[context].text + " "
        elif not clauses:
            continue
        if _SUBJECT.search(before):
            additions.append((event.model_copy(update={"qualified": True}), "qualified", context))
            taken.add(event.word)
    for previous, enabled in ((False, clauses), (True, adjacent)):
        if enabled:
            pairs = _context(lines, clocks, adjacent=previous, restarts=not previous)
            for event, scope in pairs:
                if event.word not in taken:
                    additions.append((event, scope, event.line - int(previous)))
                    taken.add(event.word)
    if not additions:
        return base
    additions.sort(key=lambda item: item[0].word)
    windows = retrieve(lines, tuple(e for e, _, _ in additions), ticks, length, "adaptive6")
    extra = tuple(
        Operation(event=e, scope=scope, context_line=context, window=window)
        for (e, scope, context), window in zip(additions, windows, strict=True)
    )
    return Index(
        version="operations-3",
        proxy_sha256=base.proxy_sha256,
        binding=fingerprint("operations-3", base.binding, [i.model_dump() for i in extra]),
        items=tuple(sorted((*base.items, *extra), key=lambda i: i.event.word)),
        unindexed=base.unindexed,
    )
