import sys
from pathlib import Path

import pytest


def test_speech_review_is_literal_and_multilingual(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.language import checked_audio, differences

    assert differences("உப்பு, சேர்க்கவும்!", "உப்பு சேர்க்கவும்")["exact"] == 1
    assert differences("நீர்", "")["word_edits"] == 1
    assert differences("one cup", "1 cup")["word_edits"] == 1
    assert differences("one two", "one three two")["word_edits"] == 1
    with pytest.raises(ValueError):
        checked_audio(b"RIFF", 500)


def test_only_pinned_hub_assets(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.language_assets import allowed, verify

    assert allowed("https://huggingface.co/id")
    for url in (
        "http://huggingface.co/file",
        "https://us.aws.cdn.hf.co.test/file",
        "https://fake@huggingface.co/f",
        "https://huggingface.co:4430/f",
    ):
        assert not allowed(url)
    example = tmp_path / "data"
    example.write_bytes(b"123")
    with pytest.raises(ValueError):
        verify(example, 3, "a" * 64)
    with pytest.raises(ValueError):
        verify(example, 4, "a" * 40)


def test_paired_sensitivity_rejects_repeats_and_drift(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.paired import compare

    first = dict(
        audio_sha256="a", file_sha256="f", reference_sha256="r", words=4, codepoints=8, word_edits=1
    )
    second = dict(first, audio_sha256="b")
    old = [first, second]
    new = [dict(first, word_edits=0), dict(second, word_edits=2)]
    score = compare(old, new)
    assert score["edits_saved"] == 0 and score["improved"] == score["worse"] == 1
    assert score["min_pp"] == -25 and score["max_pp"] == 25
    for mismatch in ([new[0]], [new[1], new[0]], [new[0], dict(new[1], reference_sha256="x")]):
        with pytest.raises(ValueError):
            compare(old, mismatch)
    with pytest.raises(ValueError):
        compare([first, first], [new[0], new[0]])
