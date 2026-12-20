import sys
from pathlib import Path

import pytest


def test_speech_screen_reuses_the_exact_same_audio(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product import screen_audio

    original, labels = screen_audio.earlier()
    assert len(labels) == 32 and len(original) == 37
    assert screen_audio.decision(False, "en") == "no-voice"
    assert screen_audio.decision(True, "en") == "english-signal"
    assert screen_audio.decision(True, "ta") == "language-unconfirmed"
    assert screen_audio.decision(True, None) == "language-unconfirmed"
    monkeypatch.setattr(screen_audio, "QUIET", "0" * 64)
    with pytest.raises(ValueError, match="different development"):
        screen_audio.earlier()


def test_speech_probe_excludes_other_sources_before_reading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product import screen_audio

    monkeypatch.setattr(screen_audio, "assets", dict)
    detector = screen_audio.Detect(live=False)
    inputs: tuple[tuple[str, dict[str, str] | None], ...] = (
        ("pumpkin", None),
        ("jollof", {}),
        ("comrel", {}),
        ("pasta", None),
    )
    for name, previous in inputs:
        with pytest.raises(ValueError, match="unregistered audio"):
            detector.probe(name, previous)
    assert detector.fresh == 0
