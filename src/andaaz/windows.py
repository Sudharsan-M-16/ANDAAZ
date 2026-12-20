"""Bounded source navigation. Candidate times are proposals, never observations."""

from bisect import bisect_left
from collections.abc import Sequence
from typing import Literal, Self

from pydantic import Field, model_validator

from andaaz.contracts import Millis, Record, Utterance
from andaaz.discovery import Event, Lines

type Policy = Literal["local3", "local6", "fixed6", "adaptive6"]
POLICIES: tuple[Policy, ...] = ("local3", "local6", "fixed6", "adaptive6")
_GRID = 125
_DELAYED = frozenset(
    [
        "add",
        "bring",
        "cook",
        "put",
        "transfer",
        "pour",
        "place",
        "set",
        "cover",
        "reduce",
        "simmer",
        "heat",
        "leave",
        "bake",
        "drop",
        "boil",
    ]
)


class Window(Record):
    word: int = Field(ge=0)
    start_ms: Millis
    stop_ms: Millis
    times: tuple[Millis, ...] = Field(max_length=6)
    outside_line: tuple[Millis, ...] = Field(max_length=6)

    @model_validator(mode="after")
    def check(self) -> Self:
        if (
            not 0 < self.stop_ms - self.start_ms <= 12_000
            or self.times != tuple(sorted(set(self.times)))
            or not all(self.start_ms <= t < self.stop_ms for t in self.times)
            or self.outside_line != tuple(t for t in self.times if t in self.outside_line)
        ):
            raise ValueError("invalid event window")
        return self


def centers(times: Sequence[int], count: int) -> tuple[int, ...]:
    if not 1 <= count <= 6:
        raise ValueError("invalid number of temporal bins")
    result: list[int] = []
    for j in range(count):
        a, b = j * len(times) // count, (j + 1) * len(times) // count
        if a < b:
            result.append(times[(a + b - 1) // 2])
    return tuple(result)


def _supplement(base: tuple[int, ...], times: tuple[int, ...]) -> tuple[int, ...]:
    """Keep every local anchor. Fill uncovered intervals, avoiding edge frames."""
    if len(times) <= 6:
        return times
    kept = set(base)
    # A long tail can otherwise take every slot. Represent both sides of a
    # spoken action where possible before filling the longest remaining gap.
    if base:
        lead = times[: bisect_left(times, base[0])]
        tail = times[bisect_left(times, base[-1]) + 1 :]
        kept.update(centers(lead, 2 if len(lead) > len(tail) else 1))
        kept.update(centers(tail, 2 if len(tail) >= len(lead) else 1))
    edges = (times[0] - _GRID, times[-1] + _GRID)
    while len(kept) < 6:
        taken = (*edges, *kept)
        kept.add(max(times, key=lambda t: min(abs(t - s) for s in taken)))
    return tuple(sorted(kept))


def _extent(
    policy: Policy, event: Event, line: Utterance, stop: int, length: int
) -> tuple[int, int]:
    if policy in ("local3", "local6"):
        return event.at_ms, stop
    if policy == "fixed6":
        return max(0, event.at_ms - 3000), min(length, event.end_ms + 5000, event.at_ms + 9000)
    if policy != "adaptive6":
        raise ValueError("unknown sampling policy")
    # Include context on each side of the spoken word. Longer lead for retrospective
    # descriptions, longer tail when a transfer or state change can follow narration.
    delayed = event.term.casefold() in _DELAYED
    lead, lag = (3000, 8000) if delayed else (4250, 5250)
    start = max(0, event.at_ms - lead, min(line.start_ms - 1000, event.at_ms - 2500))
    end = max(event.end_ms + lag, line.end_ms + 1000)
    return start, min(length, start + 12_000, end)


def retrieve(
    lines: Lines,
    events: tuple[Event, ...],
    ticks: tuple[int, ...],
    length: int,
    policy: Policy,
) -> tuple[Window, ...]:
    """Use the complete decoded 125 ms grid of a verified 24 fps proxy."""
    if not 0 < length <= 180_000 or ticks != tuple(range(0, length, _GRID)):
        raise ValueError("missing or unverified proxy ticks")
    output: list[Window] = []
    for i, event in enumerate(events):
        if event.line >= len(lines):
            raise ValueError("line missing")
        line = lines[event.line]
        if (
            not line.start_ms <= event.at_ms < event.end_ms <= line.end_ms <= length
            or line.text[event.begin : event.finish] != event.term
            or (i and (events[i - 1].word >= event.word or events[i - 1].end_ms > event.at_ms))
        ):
            raise ValueError("event not bound to its ordered speech")
        stop = min(event.at_ms + 4000, line.end_ms)
        if i + 1 < len(events) and events[i + 1].line == event.line:
            stop = min(stop, events[i + 1].at_ms)
        local = ticks[bisect_left(ticks, event.at_ms) : bisect_left(ticks, stop)]
        base = centers(local, 3)
        left, right = _extent(policy, event, line, stop, length)
        options = ticks[bisect_left(ticks, left) : bisect_left(ticks, right)]
        times = base if policy == "local3" else _supplement(base, options)
        output.append(
            Window(
                word=event.word,
                start_ms=left,
                stop_ms=right,
                times=times,
                outside_line=tuple(t for t in times if t < line.start_ms or t >= line.end_ms),
            )
        )
    return tuple(output)
