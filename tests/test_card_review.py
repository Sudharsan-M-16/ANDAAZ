"""Private card review renders only independently rebuilt claims."""

import base64
import hashlib
import json
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from andaaz.card_file import assemble, quarantine
from andaaz.card_review import review
from andaaz.contracts import Utterance
from andaaz.library import Chapter, Origin
from andaaz.library import assemble as chapter_for
from andaaz.statements import derive, transcribed

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.library import Book, catalog, films, render


def chapter(*lines: str) -> Chapter:
    origin = Origin(
        title="Recorded dish",
        credit="Private",
        source="e" * 64,
        proxy=hashlib.sha256(b"movie").hexdigest(),
        length_ms=30_000,
        offset_ms=0,
        language="ta-en",
        kind="HUMAN",
        revision="a" * 64,
        engine=None,
    )
    quotes = tuple(
        Utterance(text=text, start_ms=i * 1600 + 250, end_ms=i * 1600 + 1500)
        for i, text in enumerate(lines)
    )
    return chapter_for(origin, quotes, tuple(() for _ in quotes), tuple(range(0, 30_000, 125)))


def test_preserves_code_points_and_links_each_proof_to_this_run(tmp_path: Path) -> None:
    ch = chapter("🍲 கொஞ்சம் உப்பு.", "Two spoons ghee.", "Wait two minutes.")
    doc = transcribed(ch)
    cues = derive(doc, "j" + "1" * 32, uuid4())
    cards = assemble(ch.origin.source, doc, cues)
    checked = review(ch, doc, cues, cards)
    manifest = json.loads(checked.index)
    assert manifest["speech"] == ch.speech and manifest["source"] == ch.origin.source
    assert manifest["run"] == str(cues.run_id)
    assert len(checked.rows) == 3
    for n, row in enumerate(checked.rows):
        assert row is not None and manifest["rows"][n] == hashlib.sha256(row).hexdigest()
        data = json.loads(row)
        assert data["line"] == n and data["run"] == manifest["run"]
        assert data["quote"] == ch.quotes[n].line.text[data["begin"] : data["end"]]
        assert data["spans"] == list(cues.cues[n].span_ids)
        assert data["kind"] == "HUMAN"
        if n == 0:
            assert data["begin"] == 2 and data["unknowns"] == ["NOT_VISIBLE", "NOT_STATED"]
        if n == 1:
            assert data["amount"]["unit"] == "spoon" and data["amount"]["value"] == "2"
    movie = tmp_path / "clip.webm"
    movie.write_bytes(b"movie")
    books = (Book(ch, movie),)
    page = b"".join(render(catalog(books), films(books), "trusted", "body{}", proof=checked))
    assert base64.b64encode(checked.index) in page and ch.quotes[0].line.text.encode() not in page
    assert b'id="proof-1"' in page and b'data-proof="' in page


def test_quarantine_does_not_leak_bad_claim_or_unrelated_amount_in_other_elements() -> None:
    ch = chapter("Two spoons ghee.", "A little milk.", "Three cups sugar.")
    doc = transcribed(ch)
    cues = derive(doc, "j" + "2" * 32, uuid4())
    cards = assemble(ch.origin.source, doc, cues)
    body = json.loads(cards.model_dump_json())
    body["cue_cards"][0]["explicit_amounts"][0]["ingredient"] = "fabricated"
    survivors = quarantine(doc, cards, json.dumps(body).encode())
    proof = review(ch, doc, cues, survivors)
    assert proof.rows[0] is None and all(proof.rows[1:])
    assert json.loads(proof.index)["rows"][0] is None
    assert b"fabricated" not in proof.index and b"ghee" not in proof.index
    assert all(b"fabricated" not in b and b"ghee" not in b for b in proof.rows if b)


@pytest.mark.parametrize(
    "fault", ["source", "quote", "run", "missing", "order", "speech", "model", "proxy"]
)
def test_never_package_mismatched_evidence(fault: str) -> None:
    ch = chapter("A little ghee.", "Wait five minutes.")
    doc = transcribed(ch)
    cues = derive(doc, "j" + "1" * 32, uuid4())
    cards = assemble(ch.origin.source, doc, cues)
    if fault == "source":
        cards = cards.model_copy(update={"source_sha256": "4" * 64})
    elif fault == "quote":
        cards = cards.model_copy(
            update={
                "cue_cards": (
                    cards.cue_cards[0].model_copy(update={"original_quote": "wrong"}),
                    cards.cue_cards[1],
                )
            }
        )
    elif fault == "run":
        cues = cues.model_copy(update={"run_id": uuid4()})
    elif fault == "missing":
        cards = cards.model_copy(update={"cue_cards": cards.cue_cards[:1]})
    elif fault == "order":
        cards = cards.model_copy(update={"cue_cards": cards.cue_cards[::-1]})
    elif fault == "speech":
        ch = chapter("A little milk.", "Wait five minutes.")
    elif fault == "model":
        ch = ch.model_copy(update={"origin": ch.origin.model_copy(update={"kind": "DRAFT"})})
    else:
        ch = ch.model_copy(update={"origin": ch.origin.model_copy(update={"proxy": "4" * 64})})
    with pytest.raises(ValueError):
        review(ch, doc, cues, cards)


def test_empty_or_capped_cues_explicit() -> None:
    for lines, count, extra in [(("Just watching.",), 0, 0), (("A little milk.",) * 14, 12, 2)]:
        ch = chapter(*lines)
        doc = transcribed(ch)
        cues = derive(doc, "j" + "1" * 32, uuid4())
        cards = assemble(ch.origin.source, doc, cues)
        data = review(ch, doc, cues, cards)
        assert len(data.rows) == count
        assert json.loads(data.index)["omitted"] == extra


def test_draft_preserves_original_offsets_while_displaying_trimmed_line() -> None:
    ch = chapter("கொஞ்சம் உப்பு.")
    human = transcribed(ch)
    origin = ch.origin.model_copy(
        update={"kind": "DRAFT", "engine": f"standalone · local draft (ta) · {'f' * 64}"}
    )
    ch = ch.model_copy(update={"origin": origin})
    s = human.segments[0]
    doc = human.model_copy(
        update={
            "segments": (s.model_copy(update={"text": "  " + s.text + " "}),),
            "source": "ASR",
            "model_id": "standalone",
            "model_revision": origin.revision,
            "compute_type": "int8",
        }
    )
    cues = derive(doc, "j" + "1" * 32, uuid4(), draft=True)
    cards = assemble(ch.origin.source, doc, cues)
    data = review(ch, doc, cues, cards)
    row = data.rows[0]
    assert row is not None
    fields = json.loads(row)
    assert fields["begin"] == 0 and fields["shift"] == 2 and fields["spans"] == ["s0001:2-9"]
    bad = ch.model_copy(
        update={
            "origin": origin.model_copy(update={"engine": f"other · local draft (ta) · {'f' * 64}"})
        }
    )
    with pytest.raises(ValueError):
        review(bad, doc, cues, cards)
