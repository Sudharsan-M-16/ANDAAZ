"""Disposable owner choices exercise integrity, never human judgements."""

from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from andaaz.cache import fingerprint
from andaaz.contracts import Utterance
from andaaz.editions import (
    Binding,
    Document,
    Edit,
    Editions,
    Passage,
    Withdraw,
    apply_editions,
)
from andaaz.library import Chapter, Origin, Shelf, assemble
from andaaz.local import Permit
from andaaz.locate import Word
from andaaz.observations import FrameNote, Observation, Recommendation, subject

TICKS = tuple(range(0, 30000, 125))


@pytest.fixture
def example() -> tuple[Permit, Binding, Chapter]:
    p = Permit(
        authority="owner",
        permission_ref="unit test",
        credit="Test only",
        dish="Test",
        local_processing=True,
        public_use=False,
        sha256="a" * 64,
    )
    origin = Origin(
        title=p.dish,
        credit=p.credit,
        source=p.sha256,
        proxy="b" * 64,
        offset_ms=0,
        length_ms=30000,
        language="en",
        kind="ASR",
        engine="test",
        revision="c" * 40,
    )
    base = assemble(
        origin,
        (Utterance(start_ms=3050, end_ms=4950, text="Add salt."),),
        (
            (
                Word(text="Add", start_ms=3200, end_ms=3500),
                Word(text=" salt.", start_ms=3600, end_ms=4100),
            ),
        ),
        TICKS,
    )
    return (
        p,
        Binding(
            source=p.sha256,
            proxy=origin.proxy,
            permission=fingerprint(p.model_dump()),
            length_ms=30000,
            audio=True,
            base=base.speech,
        ),
        base,
    )


def pick(ch: Chapter) -> Observation:
    op = ch.navigation.items[0]
    return Observation(
        operation="OBSERVE",
        line=op.event.line + 1,
        word=op.event.word,
        subject=subject(ch.origin.proxy, ch.speech, op),
        frames=tuple(FrameNote(at_ms=t, detail="unknown") for t in op.window.times[:3]),
        missing=None,
    )


def request(b: Binding, n: int, change: Observation | Withdraw | Document) -> bytes:
    return (
        Edit(
            binding=b.key,
            expected_revision=n,
            request_id=str(uuid4()),
            reason="Private",
            action=change,
        )
        .model_dump_json()
        .encode()
    )


def test_visual_chain_replacement_and_withdrawal(
    tmp_path: Path, example: tuple[Permit, Binding, Chapter]
) -> None:
    p, b, base = example
    log = Editions(tmp_path, b, 1, source=(p, base))

    def latest() -> Chapter:
        return apply_editions(p, b, base, log.read(), TICKS)

    choice = pick(base)
    raw = request(b, 0, choice)
    saved = log.apply(raw)
    assert log.apply(raw) == saved
    original = latest()
    (ref,) = original.observations
    assert ref.choice == choice and ref.revision == 1 and ref.checksum == saved.digest
    assert "Private" not in original.model_dump_json()
    with pytest.raises(ValueError):
        log.apply(request(b, 0, choice))
    missing = choice.model_copy(update={"frames": (), "missing": "occluded"})
    log.apply(request(b, 1, missing))
    assert latest().observations[0].choice == missing
    log.apply(request(b, 2, Withdraw(operation="WITHDRAW", revision=2)))
    assert latest() == original
    doc = Document(
        operation="NOTES",
        language="en",
        paragraphs=(Passage(line=Utterance(start_ms=1000, end_ms=3000, text="Test only.")),),
    )
    log.apply(request(b, 3, doc))
    assert not latest().observations
    with pytest.raises(ValueError):
        log.apply(request(b, 4, choice))
    log.apply(request(b, 4, Withdraw(operation="WITHDRAW", revision=4)))
    assert latest() == original
    log.apply(request(b, 5, Withdraw(operation="WITHDRAW", revision=1)))
    assert latest() == base


def test_no_observation_without_a_verified_source(
    tmp_path: Path, example: tuple[Permit, Binding, Chapter]
) -> None:
    p, b, base = example
    a = pick(base)
    raw = request(b, 0, a)
    with pytest.raises(ValueError):
        Editions(tmp_path, b, 1).apply(raw)
    journal = Editions(tmp_path, b, 1, source=(p, base))
    for update in (
        {"line": 2},
        {"word": 991},
        {"subject": "f" * 64},
        {"frames": (*a.frames[:1], FrameNote(at_ms=29875, detail="tool"))},
    ):
        with pytest.raises(ValueError):
            journal.apply(request(b, 0, a.model_copy(update=update)))
    assert not journal.read()


def test_labels_require_ordered_supported_evidence(
    example: tuple[Permit, Binding, Chapter],
) -> None:
    choice = pick(example[2])
    first, second, third = choice.frames
    Observation.model_validate(choice.model_dump() | {"frames": (first, second)})
    for fields in (
        {"frames": ()},
        {"frames": (first,)},
        {"frames": (first, first)},
        {"frames": (third, second, first)},
        {"frames": (first, second, third, third)},
        {"missing": "off_camera"},
        {"missing": "unknown", "frames": ()},
        {"frames": ({"at_ms": 213, "detail": "tool"}, second)},
        {"frames": ({"at_ms": 0, "detail": "cooked to 90 degrees"}, second)},
    ):
        with pytest.raises(ValidationError):
            Observation.model_validate(choice.model_dump() | fields)


def test_snapshot_seals_and_versions(example: tuple[Permit, Binding, Chapter]) -> None:
    _, _, base = example
    before = Shelf(chapters=(base,)).model_dump_json()
    assert "observations" not in before
    choice = pick(base)
    r = Recommendation.create(choice, 2, "a" * 64)
    edited = Chapter.model_validate(base.model_dump() | {"observations": (r,)})
    current = Shelf(version="private-books-3", chapters=(edited,))
    assert Shelf.model_validate_json(current.model_dump_json()) == current
    assert Shelf.model_validate_json(before).model_dump_json() == before
    with pytest.raises(ValueError):
        Shelf(chapters=(edited,))
    with pytest.raises(ValueError):
        Shelf(version="private-books-3", chapters=(base,))
    with pytest.raises(ValueError):
        Chapter.model_validate(base.model_dump() | {"observations": (r, r)})
    for field in ("checksum", "seal"):
        with pytest.raises(ValueError):
            Recommendation.model_validate(r.model_dump() | {field: "b" * 64})
    with pytest.raises(ValueError):
        Chapter.model_validate(
            base.model_dump()
            | {
                "observations": (
                    Recommendation.create(
                        choice.model_copy(update={"subject": "b" * 64}), 1, "a" * 64
                    ),
                )
            }
        )


def test_words_on_manual_transcript_own_their_views(
    tmp_path: Path, example: tuple[Permit, Binding, Chapter]
) -> None:
    permit, original, _ = example
    source = original.model_copy(update={"base": None})
    log = Editions(tmp_path, source, 0, source=(permit, None))
    line = Utterance(start_ms=1000, end_ms=2000, text="Stir it.")
    words = (
        Word(start_ms=1000, end_ms=1400, text="Stir"),
        Word(start_ms=1450, end_ms=2000, text=" it."),
    )
    doc = Document(
        operation="TRANSCRIPT", language="en", paragraphs=(Passage(line=line, words=words),)
    )
    log.apply(request(source, 0, doc))

    def latest() -> Chapter:
        return apply_editions(permit, source, None, log.read(), TICKS)

    initial = latest()
    note = pick(initial)
    log.apply(request(source, 1, note))
    assert latest().observations[0].choice == note
    log.apply(request(source, 2, doc))
    assert not latest().observations and latest().speech != initial.speech
    with pytest.raises(ValueError, match="mismatched"):
        log.apply(request(source, 3, note))
    log.apply(request(source, 3, pick(latest())))
    assert latest().observations[0].revision == 4
