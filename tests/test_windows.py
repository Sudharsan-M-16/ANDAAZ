"""Visual navigation cannot replace a speech timestamp or an accepted card."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from andaaz.contracts import Utterance
from andaaz.discovery import Event
from andaaz.windows import POLICIES, Policy, Window, centers, retrieve


def operation(start: int, stop: int, term: str = "add") -> tuple[Utterance, Event]:
    return (
        Utterance(start_ms=start, end_ms=stop, text=term),
        Event(
            word=0,
            line=0,
            begin=0,
            finish=len(term),
            term=term,
            qualified=False,
            at_ms=start,
            end_ms=min(start + 250, stop),
        ),
    )


def test_clock_and_event_binding() -> None:
    line, event = operation(10, 60)
    ticks = tuple(range(0, 3000, 125))
    assert not retrieve((line,), (event,), ticks, 3000, "local3")[0].times
    assert len(retrieve((line,), (event,), ticks, 3000, "adaptive6")[0].outside_line) == 6
    with pytest.raises(ValueError):
        retrieve((line,), (event,), ticks[1:], 3000, "local3")
    with pytest.raises(ValueError):
        retrieve((line,), (event.model_copy(update={"term": "cut"}),), ticks, 3000, "fixed6")
    with pytest.raises(ValueError):
        retrieve((line,), (event, event), ticks, 3000, "local6")
    with pytest.raises(ValueError):
        retrieve((), (event,), ticks, 3000, "local3")
    with pytest.raises(ValueError):
        Window(word=0, start_ms=0, stop_ms=5000, times=(1, 1), outside_line=())
    with pytest.raises(ValueError):
        centers(ticks, 7)


def test_context_extends_past_spoken_line_without_changing_it() -> None:
    ticks = tuple(range(0, 30_000, 125))
    line, event = operation(5000, 6000, "put")
    action = retrieve((line,), (event,), ticks, 30_000, "adaptive6")[0]
    assert any(t > line.end_ms + 4000 for t in action.outside_line)
    assert any(t < event.at_ms for t in action.outside_line)
    assert line.start_ms == event.at_ms == 5000
    other, short = operation(5000, 6000, "stir")
    fast = retrieve((other,), (short,), ticks, 30_000, "adaptive6")[0]
    assert fast.stop_ms < action.stop_ms


@settings(max_examples=65)
@given(st.integers(0, 14999), st.integers(1, 15000))
def test_extensions_cannot_erase_a_local_hit(start: int, duration: int) -> None:
    line, event = operation(start, start + duration)
    ticks = tuple(range(0, 30_000, 125))
    base = retrieve((line,), (event,), ticks, 30_000, "local3")[0].times
    for policy in POLICIES:
        window = retrieve((line,), (event,), ticks, 30_000, policy)[0]
        assert len(window.times) <= 6
        assert set(base) <= set(window.times) <= set(ticks)
        assert all(
            (t in window.outside_line) == (not start <= t < line.end_ms) for t in window.times
        )


@pytest.mark.parametrize("policy", POLICIES)
@pytest.mark.parametrize(("start", "end"), [(0, 200), (29_950, 30_000)])
def test_tm03_endpoints_clamp_to_original_decoded_ticks(
    start: int, end: int, policy: Policy
) -> None:
    ticks = tuple(range(0, 30_000, 125))
    line, event = operation(start, end)
    (w,) = retrieve((line,), (event,), ticks, 30_000, policy)
    assert 0 <= w.start_ms <= start < end <= w.stop_ms <= 30_000
    assert set(w.times) <= set(ticks)
    assert all(w.start_ms <= t < w.stop_ms for t in w.times)
