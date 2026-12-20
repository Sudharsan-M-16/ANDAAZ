"""Explicit failures, assembly and cache integrity for the experimental speech path."""

import sys
from pathlib import Path

import pytest

from andaaz.dictation import Choice, Drafts, Failure, Receipt, Request, Response, Segment
from andaaz.local import Permit
from andaaz.locate import Word
from andaaz.session import lock_job

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.dictate import plan
    from scripts.editions import Media

PERMIT = Permit(
    authority="owner",
    local_processing=True,
    public_use=False,
    permission_ref="isolated test only",
    sha256="d" * 64,
    dish="sample",
    credit="test",
)
MEDIA = Media(permit=PERMIT, end_ms=30000, video="2" * 64, audio="3" * 64, gaps=None, audible=True)


def store(path: Path) -> Drafts:
    return Drafts(path, plan(MEDIA, Choice(variant="small", hint="ta")).request)


def answer() -> Response:
    word = Word(text=" கலக்கவும்.", start_ms=1100, end_ms=1700)
    segment = Segment(
        start=1.0, end=2.0, text=word.text, words=(word,), logprob=-0.5, no_speech=0.003
    )
    return Response(language="ta", speech=((1050, 2050),), segments=(segment,), elapsed_ms=3892)


def test_cache_binding_private_replay_and_corrupt_bytes(tmp_path: Path) -> None:
    db = store(tmp_path)
    row, fresh = db.run(answer)
    assert fresh and db.saved() == row
    cached, called = db.run(lambda: pytest.fail("duplicate ASR"))
    assert not called and cached == row
    chapter = cached.chapter(PERMIT)
    assert chapter.origin.kind == "DRAFT" and chapter.origin.language == "ta"
    assert chapter.origin.revision == db.request.revision and row.checksum in str(
        chapter.origin.engine
    )
    assert chapter.quotes[0].words[0].at_ms == 1100
    with pytest.raises(ValueError):
        cached.chapter(PERMIT.model_copy(update={"credit": "altered"}))
    path = db.home / "response-1.json"
    assert path.stat().st_mode & 0o077 == 0
    path.write_bytes(path.read_bytes().replace(b"3892", b"3893"))
    with pytest.raises(ValueError, match="checksum"):
        db.run(lambda: pytest.fail("invalid cache triggered ASR"))


@pytest.mark.parametrize("cause", ["voice", "runtime", "interrupted"])
def test_retries_are_explicit_limited_and_locked(tmp_path: Path, cause: str) -> None:
    db = store(tmp_path)

    def invoke() -> Failure:
        if cause == "runtime":
            raise RuntimeError("private details")
        if cause == "interrupted":
            raise KeyboardInterrupt()
        return Failure(error="NO_VOICE")

    with pytest.raises(ValueError):
        db.run(invoke, retry=True)
    if cause == "interrupted":
        with pytest.raises(KeyboardInterrupt):
            db.run(invoke)
    else:
        db.run(invoke)
    first = db.saved().result
    assert (
        isinstance(first, Failure)
        and first.error
        == {"voice": "NO_VOICE", "runtime": "RUNTIME", "interrupted": "INTERRUPTED"}[cause]
    )
    with pytest.raises(ValueError):
        db.run(answer)
    with lock_job(db.home), pytest.raises(BlockingIOError):
        db.run(answer, retry=True)
    second, fresh = db.run(lambda: Failure(error="NO_WORDS"), retry=True)
    assert fresh and second.slot == 2
    with pytest.raises(ValueError):
        db.run(answer, retry=True)
    with pytest.raises(ValueError):
        second.chapter(PERMIT)


def test_fake_turn_wrong_voice_and_forced_language_rejected(tmp_path: Path) -> None:
    q = store(tmp_path).request
    for change in ({"language": "en"}, {"speech": ((2001, 3000),)}, {"speech": ((1000, 31000),)}):
        with pytest.raises(ValueError):
            Receipt.sign(q, 1, answer().model_copy(update=change)).chapter(PERMIT)
    with pytest.raises(ValueError):
        Request.model_validate(q.model_dump() | {"revision": "a" * 40})
    other = plan(MEDIA, Choice(variant="large-v3", hint="hi"))
    assert other.request.key != q.key
    with pytest.raises(ValueError):
        plan(MEDIA.model_copy(update={"audible": False}), Choice(variant="small", hint="ta"))
    with pytest.raises(ValueError):
        Response.model_validate(answer().model_dump() | {"speech": ((10, 30), (29, 40))})


def test_bad_reservation_and_unknown_files_block_replay(tmp_path: Path) -> None:
    db = store(tmp_path)
    db.run(answer)
    (db.home / "response-2.json").symlink_to(db.home / "response-1.json")
    with pytest.raises(ValueError):
        db.saved()
    (db.home / "reserved-1").write_bytes(b"bad")
    with pytest.raises(ValueError, match="reservation"):
        db.saved()


def test_statement_draft_uses_raw_offsets_not_the_stripped_display_line(tmp_path: Path) -> None:
    from uuid import uuid4

    from andaaz.statements import derive, transcribed

    text = "   🍲 கொஞ்சம் உப்பு.  "
    segment = Segment(
        start=1,
        end=3,
        text=text,
        words=(
            Word(text="   🍲", start_ms=1000, end_ms=1200),
            Word(text=" கொஞ்சம்", start_ms=1200, end_ms=1700),
            Word(text=" உப்பு.  ", start_ms=1800, end_ms=2500),
        ),
        logprob=-1.1,
        no_speech=0.2,
    )
    response = Response(language="ta", speech=((1000, 3000),), segments=(segment,), elapsed_ms=125)
    row, _ = store(tmp_path).run(lambda: response)
    chapter = row.chapter(PERMIT)
    doc = transcribed(chapter, row)
    assert doc.segments[0].text == text and doc.runtime_ms == 125
    (cue,) = derive(doc, "j" + "a" * 32, uuid4(), draft=True).cues
    assert cue.asr_low_confidence and not cue.explicit_amounts
    assert cue.original_quote == "கொஞ்சம்" and cue.span_ids[0].startswith("s0001:5-")
    assert (cue.start_ms, cue.end_ms) == (1200, 1700)
    with pytest.raises(ValueError):
        transcribed(chapter)


def test_silent_draft_text_private_rejection_and_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import wave

    from scripts import dictate

    from andaaz.audibility import Signal
    from andaaz.inputs import digest
    from andaaz.statements import transcribed
    from andaaz.voice import Intervals

    folder = tmp_path / PERMIT.sha256
    folder.mkdir()
    audio = folder / "speech.wav"
    with wave.open(str(audio), "wb") as output:
        output.setparams((1, 2, 16000, 0, "NONE", ""))
        output.writeframes(bytes(4 * 32000) + b"\x00\x10" * (26 * 16000))

    def spans(_: Signal) -> Intervals:
        return ((4 * 16000, 8 * 16000),)

    def decode(_q: Request, _signal: Signal, speech: Intervals, _start: int) -> Response:
        valid = Segment(
            start=5.0, end=6.0, text=" Original line", words=(), logprob=-0.3, no_speech=0.05
        )
        return Response(
            language="ta", segments=(*answer().segments, valid), speech=speech, elapsed_ms=3
        )

    monkeypatch.setattr(dictate, "MANUAL", tmp_path)
    monkeypatch.setattr(dictate, "DRAFTS", tmp_path / "drafts")
    monkeypatch.setattr(dictate.voice, "activity", spans)
    monkeypatch.setattr(dictate, "whisper", decode)
    draft = plan(
        MEDIA.model_copy(update={"audio": digest(audio)}), Choice(variant="small", hint="ta")
    )
    row, _ = draft.run(lambda: dictate.decode(draft.request))
    assert row == draft.saved() and isinstance(row.result, Response) and row.result.support
    assert [item.reason for item in row.result.support] == ["DIGITAL_SILENCE", "KEEP"]
    draft_chapter = row.chapter(PERMIT)
    assert len(draft_chapter.quotes) == 1
    assert draft_chapter.quotes[0].line.text == "Original line"
    doc = transcribed(draft_chapter, row)
    assert doc.segments[0].text == " Original line" and doc.segments[0].start_ms == 5000
    changed = row.result.support[0].model_copy(update={"reason": "KEEP"})
    fake = row.result.model_copy(update={"support": (changed, row.result.support[1])})
    path = draft.home / "response-1.json"
    path.write_text(Receipt.sign(row.request, 1, fake).model_dump_json())
    with pytest.raises(ValueError, match="support"):
        draft.saved()
    path.write_text(row.model_dump_json())
    audio.write_bytes(b"changed")
    with pytest.raises(ValueError, match="audio"):
        draft.saved()


def test_missing_or_misnumbered_draft_cannot_silently_continue(tmp_path: Path) -> None:
    db = store(tmp_path)
    db.home.mkdir(parents=True, mode=0o700)
    with pytest.raises(ValueError, match="no speech draft"):
        db.saved()
    saved, _ = db.run(answer)
    marker = db.home / "reserved-2"
    marker.write_text(db.request.key)
    with pytest.raises(ValueError, match="reservation after success"):
        db.run(lambda: pytest.fail("unexpected second call"))
    marker.unlink()
    path = db.home / "response-1.json"
    path.write_text(Receipt.sign(db.request, 2, answer()).model_dump_json())
    with pytest.raises(ValueError, match="speech request mismatch"):
        db.saved()
    path.write_text(saved.model_dump_json())
    assert db.saved() == saved


def test_support_must_align_and_silent_segments_cannot_make_a_chapter(tmp_path: Path) -> None:
    from andaaz.audibility import Interval
    from andaaz.local import NoSpeech

    db = store(tmp_path)
    muted = Interval(start_ms=1000, end_ms=2000, peak=0, guard_peak=0, reason="DIGITAL_SILENCE")
    with pytest.raises(ValueError, match="misaligned"):
        Response.model_validate(
            answer().model_dump() | {"support": (muted.model_copy(update={"end_ms": 1999}),)}
        )
    row = Receipt.sign(
        db.request, 1, Response.model_validate(answer().model_dump() | {"support": (muted,)})
    )
    with pytest.raises(NoSpeech, match="ALL_SILENT"):
        row.chapter(PERMIT)


def test_oversized_draft_keeps_the_attempt_reserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from andaaz import dictation

    db = store(tmp_path)
    monkeypatch.setattr(dictation, "MAX_OUTPUT", 100)
    with pytest.raises(ValueError, match="oversized speech record"):
        db.run(answer)
    assert not (db.home / "response-1.json").exists()
    assert db.saved().result == Failure(error="INTERRUPTED")
