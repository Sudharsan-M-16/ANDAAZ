"""Synthetic timing, resource and waveform controls. No recordings or model calls."""

from fractions import Fraction

import numpy as np
import pytest

from andaaz.proxy_clock import alignment, limits, timeline


def test_trim_the_common_end_without_shifting_either_stream() -> None:
    c = limits("31.000000", "0", "31", "0.350000", "29.700")
    assert c.audio_start_ms == 350
    assert c.frames == 901
    assert c.length_ms == 30033
    assert c.playback_ms == 30000
    d = limits("31", "1.3", "30.5", "1.0", "30.6")
    assert d.audio_start_ms == -300 and d.frames == 918
    assert d.length_ms == 30600 and d.playback_ms == 30583
    for n in range(1000):
        t = limits("180", "0", f"30.{n:03d}", "0", "180")
        assert t.frames * 1000 <= (30000 + n) * 30 < (t.frames + 1) * 1000
        assert 0 <= t.length_ms - t.playback_ms <= 42


@pytest.mark.parametrize(
    "bad",
    [
        ("29.9", "0", "30", "0", "30"),
        ("181", "0", "180", "0", "180"),
        ("32", "0", "28", "0", "31"),
        ("32", "0", "32", "0.5", "29"),
        ("34", "0", "34", "3", "31"),
        ("32", "0", "32", "nan", "31"),
        ("31", "0", "31", "-3", "31"),
        ("31", "0", "32", "0", "40"),
    ],
)
def test_reject_excessive_or_ambiguous_clocks(bad: tuple[str, str, str, str, str]) -> None:
    with pytest.raises(ValueError):
        limits(*bad)


def test_cfr_must_hold_on_every_decoded_picture() -> None:
    frames = [str(i * 512) for i in range(900)]
    assert timeline(frames, Fraction(1, 15360), 900)[:4] == (0, 33, 67, 100)
    for bad in [
        frames[1:],
        [*frames, "999"],
        ["1", *frames[1:]],
        [*frames[:30], "0", *frames[31:]],
        [*frames[:850], "0", *frames[851:]],
    ]:
        with pytest.raises(ValueError):
            timeline(bad, Fraction(1, 15360), 900)
    with pytest.raises(ValueError):
        timeline(frames, Fraction(1, 15359), 900)


def test_sync_uses_independent_windows_and_rejects_mid_clip_drift() -> None:
    source = np.zeros(480000, dtype=np.float32)
    for i in range(3):
        start = (1 + 10 * i) * 16000
        source[start : start + 1200] = 0.4
    assert alignment(source, source) == (0, 0, 0)
    assert alignment(source, np.roll(source, 1600)) == (100, 100, 100)
    assert alignment(source, np.roll(source, -800)) == (-50, -50, -50)
    assert alignment(source * 0, source * 0) == (None, None, None)
    assert alignment(source + 0.1, source + 0.1) == (0, 0, 0)
    changed = source.copy()
    changed[160000:320000] = np.roll(changed[160000:320000], 1920)
    for bad in (changed, np.roll(source, -2400), source * 0, source[:-4800], source[::2]):
        with pytest.raises(ValueError):
            alignment(source, bad)
    with pytest.raises(ValueError):
        alignment(source, source * np.float32(np.nan))


@pytest.mark.parametrize("ms", [-101, 101, -105, 106])
def test_even_a_sub_block_excess_requires_rejection(ms: int) -> None:
    signal = np.zeros(480000, dtype=np.float32)
    signal[24000:26000] = 0.4
    with pytest.raises(ValueError):
        alignment(signal, np.roll(signal, ms * 16))


def test_stationary_signal_cannot_prove_synchronization() -> None:
    signal = np.ones(480000, dtype=np.float32) * np.float32(0.2)
    assert alignment(signal, signal) == (None, None, None)
    damaged = signal.copy()
    damaged[20000:120000] = 0
    with pytest.raises(ValueError):
        alignment(signal, damaged)


def test_receipt_requires_the_correct_presentation_digest() -> None:
    from andaaz.cache import fingerprint
    from andaaz.proxy_clock import Clock

    ticks = timeline([str(i) for i in range(900)], Fraction(1, 30), 900)
    receipt = Clock(
        source="a" * 64,
        proxy="c" * 64,
        presentation=fingerprint(ticks),
        rotation=90,
        bounds=limits("30", "0", "30", "0", "30"),
        proxy_shift_ms=(0, 0, 0),
        playback_shift_ms=(None, None, None),
    )
    with pytest.raises(ValueError):
        Clock.model_validate({**receipt.model_dump(), "presentation": "0" * 64})
    with pytest.raises(ValueError):
        Clock.model_validate({**receipt.model_dump(), "bounds": limits("31", "0", "31", "0", "31")})


def test_moderate_offsets_cannot_add_up_to_large_relative_drift() -> None:
    signal = np.zeros(480000, dtype=np.float32)
    for t in (24000, 210000, 365000):
        signal[t : t + 2000] = 0.2
    got = signal.copy()
    got[:160000] = np.roll(signal[:160000], 1280)
    got[320000:] = np.roll(signal[320000:], -640)
    with pytest.raises(ValueError):
        alignment(signal, got)
