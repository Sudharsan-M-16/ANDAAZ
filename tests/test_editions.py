"""Owner input is never used as independent reference data."""

import json
from pathlib import Path
from uuid import uuid4

import pytest

from andaaz.cache import fingerprint
from andaaz.contracts import Utterance
from andaaz.editions import (
    Binding,
    Document,
    Edit,
    Editions,
    Passage,
    Position,
    Withdraw,
    active,
    apply_editions,
)
from andaaz.library import Origin, assemble
from andaaz.local import Permit
from andaaz.locate import Word
from andaaz.session import lock_job


def authorized() -> Permit:
    return Permit(
        authority="owner",
        permission_ref="test",
        credit="Unit test",
        dish="Example",
        local_processing=True,
        public_use=False,
        sha256="a" * 64,
    )


def binding() -> Binding:
    p = authorized()
    return Binding(
        source=p.sha256,
        proxy="c" * 64,
        permission=fingerprint(p.model_dump()),
        length_ms=30000,
        audio=True,
        base=None,
    )


def payload(identity: Binding, n: int, op: Document | Position | Withdraw) -> bytes:
    return (
        Edit(
            binding=identity.key,
            request_id=str(uuid4()),
            expected_revision=n,
            reason="Test only",
            action=op,
        )
        .model_dump_json()
        .encode()
    )


def document() -> Document:
    return Document(
        operation="TRANSCRIPT",
        language="ta-en",
        paragraphs=(
            Passage(
                line=Utterance(start_ms=1000, end_ms=2900, text="Add உப்பு."),
                words=(
                    Word(text="Add", start_ms=1000, end_ms=1700),
                    Word(text=" உப்பு.", start_ms=1800, end_ms=2800),
                ),
            ),
            Passage(line=Utterance(start_ms=3000, end_ms=4100, text="மெதுவாக கலக்கவும்.")),
        ),
    )


TICKS = tuple(range(0, 30000, 125))


def test_owner_replay_survives_reopen_and_withdrawal_without_changing_original(
    tmp_path: Path,
) -> None:
    p = authorized()
    b = binding()
    base = assemble(
        Origin(
            title=p.dish,
            credit=p.credit,
            source=b.source,
            proxy=b.proxy,
            offset_ms=0,
            length_ms=b.length_ms,
            language="en",
            kind="ASR",
            engine="Test only",
            revision="a" * 40,
        ),
        (Utterance(start_ms=1000, end_ms=2000, text="Add salt."),),
        ((),),
        TICKS,
    )
    b = b.model_copy(update={"base": base.speech})
    log = Editions(tmp_path, b, 1)
    raw = payload(b, 0, Position(operation="REPLAY", line=1, at_ms=5125))
    first = log.apply(raw)
    assert log.apply(raw) == first
    result = apply_editions(p, b, base, log.read(), TICKS)
    assert result.speech == base.speech and result.replays[0].at_ms == 5125
    assert result.quotes[0].line.start_ms == 1000 and not base.replays
    change = log.apply(payload(b, 1, document()))
    other = Editions(tmp_path, b, 1)
    revised = apply_editions(p, b, base, other.read(), TICKS)
    assert revised.origin.kind == "HUMAN" and revised.origin.revision == change.digest
    assert revised.speech != base.speech and not revised.replays
    assert len(revised.quotes[0].words) == 2 and not revised.quotes[1].words
    assert revised.quotes[1].line.text == "மெதுவாக கலக்கவும்."
    with pytest.raises(ValueError, match="last active"):
        other.apply(payload(b, 2, Withdraw(operation="WITHDRAW", revision=1)))
    other.apply(payload(b, 2, Withdraw(operation="WITHDRAW", revision=2)))
    assert apply_editions(p, b, base, log.read(), TICKS) == result
    other.apply(payload(b, 3, Withdraw(operation="WITHDRAW", revision=1)))
    assert len(other.read()) == 4 and not active(other.read())
    assert apply_editions(p, b, base, log.read(), TICKS) == base
    assert first == other.apply(raw)


def test_rejects_changed_stale_or_cross_source_edits(tmp_path: Path) -> None:
    b = binding()
    journal = Editions(tmp_path, b, 0)
    raw = payload(b, 0, document())
    with pytest.raises(ValueError, match="binding"):
        journal.apply(raw.replace(b.key.encode(), b"1" * 64))
    with pytest.raises(ValueError):
        journal.apply(
            raw.replace(b'"expected_revision":0', b'"expected_revision":4,"expected_revision":0')
        )
    journal.apply(raw)
    with pytest.raises(ValueError, match="retry"):
        journal.apply(raw.replace(b"Test only", b"Different"))
    with pytest.raises(ValueError, match="revision"):
        journal.apply(payload(b, 0, document()))
    with pytest.raises(ValueError, match="source"):
        apply_editions(
            authorized().model_copy(update={"credit": "changed"}), b, None, journal.read(), TICKS
        )
    with pytest.raises(ValueError, match="source"):
        apply_editions(authorized(), b, None, journal.read(), TICKS[1:])
    with lock_job(journal.folder), pytest.raises(BlockingIOError):
        journal.apply(payload(b, 1, document()))
    assert len(journal.read()) == 1


@pytest.mark.parametrize(("line", "time"), [(1, 1), (1, 30000), (3, 125)])
def test_invalid_temporal_revision(line: int, time: int, tmp_path: Path) -> None:
    b = binding()
    log = Editions(tmp_path, b, 0)
    op = Position(operation="REPLAY", line=line, at_ms=time)
    with pytest.raises(ValueError):
        log.apply(payload(b, 0, op))
    log.apply(payload(b, 0, document()))
    with pytest.raises(ValueError):
        log.apply(payload(b, 1, op))
    assert len(log.read()) == 1


def test_no_speech_or_fake_word_clocks(tmp_path: Path) -> None:
    b = binding().model_copy(update={"audio": False})
    log = Editions(tmp_path, b, 0)
    with pytest.raises(ValueError, match="notes"):
        log.apply(payload(b, 0, document()))
    with pytest.raises(ValueError, match="no timed"):
        apply_editions(authorized(), b, None, (), TICKS)
    notes = document().model_copy(update={"operation": "NOTES"})
    log.apply(payload(b, 0, notes))
    assert apply_editions(authorized(), b, None, log.read(), TICKS).origin.kind == "NOTES"
    bad = json.loads(notes.model_dump_json())
    bad["paragraphs"][0]["words"][0]["text"] = "Wrong"
    with pytest.raises(ValueError, match="unbound"):
        Document.model_validate_json(json.dumps(bad))
    bad = json.loads(notes.model_dump_json())
    bad["paragraphs"][1]["line"]["start_ms"] = 2800
    with pytest.raises(ValueError, match="extent"):
        Document.model_validate_json(json.dumps(bad))
    late = Document(
        operation="NOTES",
        language="hi",
        paragraphs=(Passage(line=Utterance(start_ms=29900, end_ms=30001, text="नमक")),),
    )
    with pytest.raises(ValueError, match="outside"):
        log.apply(payload(b, 1, late))


@pytest.mark.parametrize("damage", ["chain", "gap", "link", "mode", "partial"])
def test_fail_closed_after_damage(tmp_path: Path, damage: str) -> None:
    b = binding()
    log = Editions(tmp_path, b, 0)
    log.apply(payload(b, 0, document()))
    log.apply(payload(b, 1, document()))
    first = log.folder / "001.json"
    if damage == "chain":
        first.write_bytes(first.read_bytes().replace(b"Test only", b"Other"))
    if damage == "gap":
        first.rename(tmp_path / "moved")
    if damage == "link":
        first.rename(tmp_path / "moved")
        first.symlink_to(tmp_path / "moved")
    if damage == "mode":
        first.chmod(0o640)
    if damage == "partial":
        (log.folder / ".pending-test").write_bytes(b"oops")
    with pytest.raises((ValueError, OSError)):
        log.read()


def test_history_size_and_count_limits_preserve_prior_revisions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from andaaz import editions

    identity = binding()
    with pytest.raises(ValueError, match="missing base"):
        Editions(tmp_path, identity, 1)
    journal = Editions(tmp_path, identity, 0)
    with pytest.raises(ValueError, match="edit too large"):
        journal.apply(b" " * (editions.MAX_RECORD + 1))
    assert journal.read() == ()
    initial = journal.apply(payload(identity, 0, document()))
    raw = payload(identity, 1, Position(operation="REPLAY", line=1, at_ms=125))
    with monkeypatch.context() as patch:
        patch.setattr(editions, "MAX_BYTES", len(initial.model_dump_json().encode()))
        with pytest.raises(ValueError, match="history limit reached"):
            journal.apply(raw)
        assert journal.read() == (initial,)
    second = journal.apply(raw)
    with monkeypatch.context() as patch:
        patch.setattr(editions, "MAX_BYTES", 1)
        with pytest.raises(ValueError, match="excessive history"):
            journal.read()
    with monkeypatch.context() as patch:
        patch.setattr(editions, "MAX_CHANGES", 1)
        with pytest.raises(ValueError, match="too many edits"):
            journal.read()
    end = journal.apply(payload(identity, 2, Withdraw(operation="WITHDRAW", revision=2)))
    with pytest.raises(ValueError, match="last active revision"):
        active((initial, end))
    assert active(journal.read()) == [initial] and journal.read()[1] == second


def test_transcript_rejects_hidden_control_characters() -> None:
    with pytest.raises(ValueError, match="invalid transcript character"):
        Document(
            operation="TRANSCRIPT",
            language="en",
            paragraphs=(Passage(line=Utterance(start_ms=0, end_ms=800, text="Add\nwater")),),
        )
