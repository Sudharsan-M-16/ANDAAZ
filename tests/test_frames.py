"""Time and visibility rules apply before any model could see a frame."""

from dataclasses import replace
from itertools import combinations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from andaaz.frame_grid import (
    HEIGHT,
    WIDTH,
    Quality,
    extended_bounds,
    grid,
    measure,
    pick,
    selected,
)
from andaaz.v1 import CueCandidate, Frame


def cue() -> CueCandidate:
    return CueCandidate(
        cue_id="c01",
        order=1,
        category="STATE",
        needs_visual=True,
        original_quote="golden brown",
        span_ids=("s01:0-12",),
        start_ms=2500,
        end_ms=3500,
        window_start_ms=0,
        window_end_ms=6000,
        time_precision="SEGMENT",
        asr_low_confidence=False,
        explicit_amounts=(),
        candidate_frames=(),
        detector_version="example",
    )


def frame(hint: str = "OK") -> Frame:
    return Frame.model_validate(
        dict(
            frame_id="c01-f01",
            timestamp_ms=2500,
            width=960,
            height=540,
            blur_score=40.0,
            luminance=110.0,
            sha256="a" * 64,
            storage_key="example",
            visibility_hint=hint,
            model_sha256="b" * 64,
            proxy_sha256="c" * 64,
            display_asset_id="example",
        )
    )


def test_actual_pts_ties_and_midpoint_are_inside_the_window() -> None:
    ticks = (0, 99, 101, 600, 1060, 1080, 1603, 2105, 2600, 3100)
    assert grid(ticks, 100, 2600, 1070) == (101, 600, 1060, 1080, 1603, 2105)
    assert grid(ticks, 0, 1000, 100) == (0, 99, 600)
    assert grid(ticks, 1, 90, 44) == ()
    assert grid((), 1, 90, 44) == ()
    assert grid((0, 125, 250, 375, 500, 625), 0, 650, 375) == (0, 375, 500)
    for bad in ((0, 1, 1), (3, 1), (-1, 0, 20)):
        with pytest.raises(ValueError):
            grid(bad, 0, 250, 22)
    for args in ((0, 0, 0), (1, 50, 50), (0, 15001, 400)):
        with pytest.raises(ValueError):
            grid(ticks, *args)


def test_optional_extension_preserves_both_boundaries() -> None:
    assert extended_bounds(0, 5000, 12000) == (0, 12000)
    assert extended_bounds(23000, 30000, 30000) == (15000, 30000)
    assert extended_bounds(5500, 13500, 20000) == (2000, 17000)
    assert extended_bounds(0, 8000, 30000) == (0, 15000)


def test_tm05_no_model_labels_for_empty_low_dark_or_uncertain() -> None:
    source = cue()
    assert selected(source) == ("FRAMES_NONE", ())
    for hint in ("LOW", "DARK"):
        assert selected(source.model_copy(update={"candidate_frames": (frame(hint),)})) == (
            "LOW",
            (),
        )
    active = source.model_copy(update={"candidate_frames": (frame(),)})
    assert selected(active) == ("READY", ("c01-f01",))
    assert selected(active.model_copy(update={"asr_low_confidence": True})) == ("ASR_UNCLEAR", ())
    assert selected(source.model_copy(update={"needs_visual": False})) == ("TEXT_ONLY", ())


def test_laplacian_and_hash_come_from_full_frame() -> None:
    black = measure(0, bytes(WIDTH * HEIGHT))
    assert (black.at, black.mean, black.variance, black.signature) == (0, 0, 0, 0)
    grey = measure(500, bytes([128]) * (WIDTH * HEIGHT))
    assert grey.mean == 128 and grey.variance == 0
    stripes = measure(1000, bytes([0, 255]) * (WIDTH * HEIGHT // 2))
    assert stripes.mean == 127.5 and stripes.variance > 10000
    descending = measure(1500, bytes(255 - i // 2 for i in range(WIDTH)) * HEIGHT)
    assert descending.signature.bit_count() == 64
    with pytest.raises(ValueError):
        measure(0, b"truncated")


def sample(at: int, level: int = 80, signature: int | None = None) -> Quality:
    return Quality(
        at, 100, level, (255 << ((at // 500) % 8 * 8)) if signature is None else signature
    )


def test_deduplication_blur_threshold_and_earlier_ties() -> None:
    # A still scene can produce a single image. Never fill other bins with duplicates.
    base = sample(3000, 50, 0)
    almost = replace(base, at=2500, signature=31, variance=120)
    other = replace(base, at=4000, signature=63)
    assert [(x.at, h) for x, h in pick((almost, base, other), 0, 6000, 3000)] == [
        (3000, "OK"),
        (4000, "OK"),
    ]
    assert pick((sample(500, 39),), 0, 6000, 3000)[0][1] == "LOW"
    assert pick((sample(500, 40),), 0, 6000, 3000)[0][1] == "OK"
    dark = replace(base, mean=24.999)
    assert pick((dark,), 0, 6000, 3000)[0][1] == "DARK"
    assert pick((), 0, 6000, 3000) == ()
    relative = pick((sample(0, 200), sample(1000, 200), sample(3000, 60)), 0, 6000, 3000)
    assert relative[-1][1] == "LOW"
    sharp = pick((sample(0), sample(500, 100), sample(3000)), 0, 6000, 3000)
    assert [v.at for v, _ in sharp] == [500, 3000]
    earlier = pick((sample(0), sample(500), sample(3000)), 0, 6000, 3000)
    assert [v.at for v, _ in earlier] == [0, 3000]


def test_low_midpoint_cannot_suppress_a_usable_neighbor() -> None:
    low = sample(3000, 3, 123)
    good = replace(low, at=2500, variance=100)
    assert pick((good, low), 0, 6000, 3000) == ((good, "OK"), (low, "LOW"))


@given(st.lists(st.integers(0, 2**64 - 1), min_size=1, max_size=30))
def test_temporal_selection_is_ordered_diverse_and_never_loses_midpoint(bits: list[int]) -> None:
    rows = tuple(sample(i * 500, 100, b) for i, b in enumerate(bits))
    choices = pick(rows, 0, 15000, 7500)
    times = [r.at for r, _ in choices]
    assert 1 <= len(times) <= 6 and times == sorted(set(times))
    assert min(rows, key=lambda r: (abs(r.at - 7500), r.at)).at in times
    assert all(
        (a.signature ^ b.signature).bit_count() > 5 for (a, _), (b, _) in combinations(choices, 2)
    )
    assert choices == pick(rows, 0, 15000, 7500)
