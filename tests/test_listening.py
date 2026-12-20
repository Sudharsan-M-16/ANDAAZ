"""Small synthetic audio and injected profiles. No provider or private recording in unit tests."""

import base64
import json
import sys
from collections.abc import Callable
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from andaaz.listening import Audio, Bookmarks, Note, change, current, decode
from andaaz.local import Permit
from andaaz.session import lock_job
from andaaz.sound import Profile, window_count

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts import listen

PERMIT = Permit(
    authority="owner",
    local_processing=True,
    public_use=False,
    permission_ref="unit",
    sha256="a" * 64,
    dish="Soup </h1><script>bad()</script>",
    credit="Owner",
)
SIGNAL = b"\x40\x00\x80\xff" * 240_000


def wav(pcm: bytes) -> bytes:
    return base64.b64decode(listen.wav(pcm).split(",")[1], validate=True)


def decoded(data: bytes) -> Audio:
    return decode(PERMIT, "b" * 64, sha256(data).hexdigest(), 30_000, data)


def mock(pcm: bytes) -> Profile:
    samples = len(pcm) // 2
    return Profile(
        pcm=sha256(pcm).hexdigest(),
        samples=samples,
        windows=((499999, 500000, 0, 1000000, 1000000),) * (window_count(samples) - 1)
        + ((0, 500000, 500001, 0, 0),),
        embedding=(31250,) * 1024,
    )


def unused() -> Callable[[bytes], Profile]:
    raise AssertionError("unauthorized inference")


@pytest.fixture
def book(tmp_path: Path) -> Bookmarks:
    return Bookmarks(tmp_path / "private", decoded(wav(SIGNAL)), lambda: None)


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"RIFF",
        wav(bytes(len(SIGNAL))),
        wav(SIGNAL)[:-3],
        wav(SIGNAL[:-1602]),
        wav(SIGNAL + b"\x01" * 1602),
        wav(SIGNAL).replace((16000).to_bytes(4, "little"), (8000).to_bytes(4, "little"), 1),
    ],
    ids=["empty", "header", "silence", "short", "gap", "excess", "rate"],
)
def test_reject_malformed_or_misaligned(raw: bytes) -> None:
    with pytest.raises(ValueError):
        decoded(raw)


def test_bound_clock(book: Bookmarks) -> None:
    raw = wav(SIGNAL)
    assert decoded(wav(SIGNAL + b"\x01" * 1600)).pcm == SIGNAL
    assert decoded(wav(SIGNAL[:-1600])).pcm == SIGNAL[:-1600]
    with pytest.raises(ValueError, match="hash"):
        decode(PERMIT, "b" * 64, "c" * 64, 30000, raw)
    with pytest.raises(ValueError, match="clock"):
        type(book.audio.subject).model_validate(
            book.audio.subject.model_dump() | {"samples": 480001}
        )
    with pytest.raises(ValueError, match="samples"):
        replace(book, audio=replace(book.audio, pcm=SIGNAL[2:])).run(unused)


def test_exact_frame_and_safe_text(book: Bookmarks) -> None:
    row, fresh = book.run(lambda: mock)
    assert fresh
    assert book.run(unused) == (row, False)
    assert book.run(unused, retry=True) == (row, False)
    assert book.review() == (row, ())
    path = listen.export(PERMIT, book, row)
    assert listen.export(PERMIT, book, row) == path
    body = path.read_text()
    assert "Weak match" in body and body.count("Unverified match") == 2
    assert "&lt;script&gt;" in body and "<script>bad" not in body
    assert 'data-sample="0"' in body and body.count("<article ") == 3
    assert "0.500000" in body and "1.000000" not in body
    assert PERMIT.sha256 not in body and PERMIT.permission_ref not in body
    _, start, end = row.profile.peak(2)
    assert end == 480000
    assert listen.wav(SIGNAL[2 * start :]) in body
    with pytest.raises(ValueError, match="source"):
        listen.page(PERMIT.model_copy(update={"credit": "Substitute"}), book.audio, row)
    path.write_bytes(b"invalid")
    with pytest.raises(ValueError, match="changed"):
        listen.export(PERMIT, book, row)


def test_no_silent_retry_or_mismatched_output(book: Bookmarks) -> None:
    with pytest.raises(ValueError, match="explicit"):
        book.run(unused, retry=True)
    with pytest.raises(ValueError, match="binding"):
        book.run(lambda: lambda x: mock(x[2:]))
    with pytest.raises(ValueError, match="explicit"):
        book.run(unused)
    with pytest.raises(ValueError, match="completed"):
        book.review()
    row, fresh = book.run(lambda: mock, retry=True)
    assert fresh and row.slot == 2
    path = book.folder / "response-2.json"
    data = json.loads(path.read_bytes())
    data["elapsed_us"] += 1
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="binding"):
        book.run(unused)
    path.unlink()
    with pytest.raises(ValueError, match="explicit"):
        book.run(unused, retry=True)


def test_reservation_and_note_corruption(book: Bookmarks) -> None:
    row, _ = book.run(lambda: mock)
    other = replace(book, audio=decoded(wav(SIGNAL[::-1])))
    with pytest.raises(ValueError, match="reservation"):
        other.run(unused)
    (book.folder / "note-001.json").write_text("{")
    with pytest.raises(ValueError):
        book.review()
    (book.folder / "note-001.json").unlink()
    (book.folder / "extra").symlink_to(book.folder / "response-1.json")
    with pytest.raises(ValueError, match="unbound"):
        book.review(change((), row, 0, "heard"))


def test_owner_binding_and_revision(book: Bookmarks) -> None:
    row, _ = book.run(lambda: mock)
    a = change((), row, 1, "heard")
    assert book.review(a) == (row, (a,))
    assert book.review(a) == (row, (a,))
    with pytest.raises(ValueError, match="stale"):
        book.review(change((), row, 0, "uncertain"))
    for index, state in [(3, "heard"), (2, "xxx"), (-1, "not_heard")]:
        with pytest.raises(ValueError):
            Note.model_validate(a.model_dump() | {"index": index, "state": state})
    with pytest.raises(ValueError, match="no note"):
        change((a,), row, 1, "heard")
    with pytest.raises(ValueError, match="no note"):
        change((a,), row, 0, "withdrawn")
    b = change((a,), row, 1, "withdrawn")
    assert current(book.review(b)[1], 1) == "withdrawn"
    assert current(book.review()[1], 0) is None
    assert not (book.folder / "note-003.json").exists()
    (book.folder / "note-001.json").unlink()
    with pytest.raises(ValueError, match="unbound"):
        book.review()


def test_private_lock_and_revocation(book: Bookmarks) -> None:
    def refuse() -> None:
        raise ValueError("withdrawn")

    revoked = replace(book, recheck=refuse)
    with pytest.raises(ValueError, match="withdrawn"):
        revoked.run(lambda: mock)
    assert not (book.folder / "reserved-1").exists()
    row, _ = book.run(lambda: mock)
    with lock_job(book.folder), pytest.raises(BlockingIOError):
        book.review()
    with pytest.raises(ValueError, match="withdrawn"):
        revoked.review(change((), row, 1, "heard"))
    with pytest.raises(ValueError, match="withdrawn"):
        listen.export(PERMIT, revoked, row)
    assert not list(book.folder.glob("*.html"))
    assert not list(book.folder.glob("note-*"))


def test_wrong_sound_slot_and_changed_review_chain(
    book: Bookmarks, monkeypatch: pytest.MonkeyPatch
) -> None:
    from andaaz import listening
    from andaaz.cache import fingerprint

    row, _ = book.run(lambda: mock)
    with pytest.raises(ValueError, match="invalid mean vector"):
        Profile.model_validate(row.profile.model_dump() | {"embedding": (0,) * 1024})
    other = row.model_copy(
        update={
            "slot": 2,
            "checksum": fingerprint(row.subject.key, 2, row.elapsed_us, row.profile.model_dump()),
        }
    )
    path = book.folder / "response-1.json"
    path.write_text(other.model_dump_json())
    with pytest.raises(ValueError, match="different sound request"):
        book.run(unused)
    path.write_text(row.model_dump_json())
    first = change((), row, 1, "heard")
    second = change((first,), row, 0, "uncertain")
    book.review(first)
    book.review(second)
    with monkeypatch.context() as patch:
        patch.setattr(listening, "MAX_NOTES", 2)
        assert book.review() == (row, (first, second))
    latest = book.folder / "note-002.json"
    latest.write_text(second.model_copy(update={"state": "heard"}).model_dump_json())
    with pytest.raises(ValueError, match="changed listening note"):
        book.review()
    latest.write_text(change((), row, 0, "heard").model_dump_json())
    with pytest.raises(ValueError, match="broken note history"):
        book.review()
    latest.write_text(second.model_dump_json())
    assert book.review() == (row, (first, second))
