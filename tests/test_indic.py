"""Explicit local Indic drafts, including failures and private retirement."""

import sys
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import numpy as np
import pytest

from andaaz.dictation import (
    Choice,
    Drafts,
    Failure,
    IndicSegment,
    Receipt,
    Response,
    Segment,
    voice_windows,
)
from andaaz.local import Permit
from andaaz.statements import derive

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts import dictate, editions, indic, ingest, retire, statements
    from scripts.product import ctc_assets

PERMIT = Permit(
    authority="owner",
    local_processing=True,
    public_use=False,
    permission_ref="isolated test",
    sha256="c" * 64,
    dish="example",
    credit="test",
)
MEDIA = editions.Media(
    permit=PERMIT, end_ms=30000, video="5" * 64, audio="7" * 64, gaps=None, audible=True
)
SPEECH = ((250, 2450), (4000, 6500))


def plan(lang: str = "ta") -> Drafts:
    return dictate.plan(MEDIA, Choice.model_validate({"variant": "indic", "hint": lang}))


def answer() -> Response:
    return Response(
        language="ta",
        speech=SPEECH,
        elapsed_ms=47,
        segments=(IndicSegment(start=0.25, end=2.45, text="இரண்டு கரண்டி நெய்."),),
    )


def test_draft_binds_language_and_revision() -> None:
    assert plan().request.revision == ctc_assets.REV
    assert plan().request.key != plan("hi").request.key
    for hint in ("en", "auto", "ta-en", "Hindi"):
        with pytest.raises(ValueError):
            plan(hint)
        with pytest.raises(ValueError):
            type(plan().request).model_validate(plan().request.model_dump() | {"hint": hint})


def test_each_window_is_within_one_detected_span() -> None:
    assert voice_windows(SPEECH, 30000) == SPEECH
    assert voice_windows(((250, 12251), (18001, 30045)), 30000) == (
        (250, 6250),
        (6250, 12251),
        (18001, 30000),
    )
    for spans in (((30000, 30016),), ((20, 15),), ((5, 505), (504, 670)), ((0, 30051),)):
        with pytest.raises(ValueError):
            voice_windows(spans, 30000)


def test_short_drafts_have_no_fabricated_clocks_or_confidence(tmp_path: Path) -> None:
    db = Drafts(tmp_path, plan().request)
    row, fresh = db.run(answer)
    assert fresh and row == db.saved()
    assert db.run(lambda: pytest.fail("unexpected second decode")) == (row, False)
    book = row.chapter(PERMIT)
    assert book.origin.kind == "DRAFT" and book.origin.language == "ta"
    assert "indicconformer" in str(book.origin.engine)
    assert not book.quotes[0].words
    bound = statements.bind(PERMIT, book, row)
    doc = bound.speech
    assert (
        bound.automated and doc.compute_type == "float32" and doc.model_revision == ctc_assets.REV
    )
    assert doc.model_id and doc.model_id.endswith("/ta") and doc.runtime_ms == 47
    assert doc.segments[0].uncertain() and not doc.segments[0].words
    assert doc.segments[0].text == book.quotes[0].line.text
    assert (doc.segments[0].start_ms, doc.segments[0].end_ms) == SPEECH[0]
    assert not any(x.explicit_amounts for x in derive(doc, bound.job, uuid4(), draft=True).cues)
    with pytest.raises(ValueError):
        row.chapter(PERMIT.model_copy(update={"dish": "changed"}))


def test_cannot_substitute_whisper_scores_or_different_voice_span() -> None:
    seg = Segment(start=0.25, end=2.45, text="hello", words=(), logprob=0, no_speech=0.1)
    whisper = dictate.plan(MEDIA, Choice(variant="small", hint="ta"))
    with pytest.raises(ValueError):
        Receipt.sign(whisper.request, 1, answer())
    for altered in (
        (seg,),
        (IndicSegment(start=0.25, end=6.5, text="cross gap"),),
        (IndicSegment(start=0.26, end=2.45, text="altered"),),
        answer().segments * 2,
    ):
        with pytest.raises(ValueError):
            Receipt.sign(plan().request, 1, answer().model_copy(update={"segments": altered}))
    with pytest.raises(ValueError):
        Receipt.sign(plan("hi").request, 1, answer())


def test_only_voiced_nonzero_samples_reach_decoder() -> None:
    samples = np.zeros(30 * 16000, dtype=np.float32)
    samples[4000:39200] = 0.2
    windows: list[int] = []
    out = indic.recognize(samples, SPEECH, 30000, lambda x: windows.append(len(x)) or "நெய்")
    assert windows == [35200]
    assert out == (IndicSegment(start=0.25, end=2.45, text="நெய்"),)
    assert not indic.recognize(samples, SPEECH, 30000, lambda x: "   ")
    with pytest.raises(ValueError):
        indic.recognize(samples, SPEECH, 30000, lambda x: "a" * 501)


def test_retirement_finds_both_success_and_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path.cwd()
    monkeypatch.chdir(tmp_path)
    ingest.INBOX.mkdir(parents=True)
    Path("data/sources").symlink_to(root / "data/sources", target_is_directory=True)
    (ingest.INBOX / "recording").write_bytes(b"synthetic")
    permit = PERMIT.model_copy(update={"sha256": sha256(b"synthetic").hexdigest()})
    (ingest.INBOX / "permission.json").write_text(permit.model_dump_json())
    folder = editions.MANUAL / permit.sha256
    folder.mkdir(parents=True)
    (folder / "clip.webm").write_bytes(b"picture")
    (folder / "speech.wav").write_bytes(b"audio")
    meta = MEDIA.model_copy(
        update={
            "permit": permit,
            "video": sha256(b"picture").hexdigest(),
            "audio": sha256(b"audio").hexdigest(),
        }
    )
    (folder / "media.json").write_text(meta.model_dump_json())
    tamil = dictate.plan(meta, Choice(variant="indic", hint="ta"))
    hindi = dictate.plan(meta, Choice(variant="indic", hint="hi"))
    tamil.run(answer)
    hindi.run(lambda: Failure(error="NO_WORDS"))
    removal = retire.preview()
    assert tamil.home in removal.directories and hindi.home in removal.directories
    assert retire.apply(removal.confirmation) == len(removal.files)
    assert not tamil.home.exists() and not hindi.home.exists()
    with pytest.raises(ValueError):
        tamil.run(answer)


def test_unverified_model_cannot_start() -> None:
    samples = np.zeros(30 * 16000, dtype=np.float32)
    request = plan().request
    for q in (
        request.model_copy(update={"config": "0" * 64}),
        request.model_copy(update={"revision": "0" * 40}),
        dictate.plan(MEDIA, Choice(variant="small", hint="ta")).request,
    ):
        with pytest.raises(ValueError, match="configuration"):
            indic.decode(q, samples, SPEECH, 0)


def test_draft_does_not_gain_confidence_or_word_records() -> None:
    segment = answer().segments[0].model_dump()
    for fake in ({"logprob": -0.3}, {"no_speech": 0.1}, {"words": ({"text": "wrong"},)}):
        with pytest.raises(ValueError):
            IndicSegment.model_validate(segment | fake)
