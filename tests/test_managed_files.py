"""Exercise owner file safeguards on synthetic playback and interrupted media jobs."""

import base64
import json
from hashlib import sha256
from pathlib import Path

import pytest

from andaaz import retirement, session
from andaaz.contracts import Asr, ProviderInfo, Transcript, Utterance
from andaaz.library import Origin, Shelf, assemble
from andaaz.local import LocalLesson, LocalSource, Permit

SOURCE = "f" * 64
VIDEO = b"offline fixture" * 5000
PROVIDER = ProviderInfo(
    route="local", model="test", digest="a" * 64, prompt_version="test", config_sha256="c" * 64
)
LINE = Utterance(start_ms=100, end_ms=900, text="Hello.")


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def lesson(clip: bytes, *, wrong: str = "") -> bytes:
    model = LocalLesson(
        source=LocalSource(dish="Example", credit="Test", sha256=SOURCE, end_ms=30000),
        video_sha256=digest(VIDEO),
        provider=PROVIDER,
        moments=(),
        transcript=Transcript(
            source_sha256=SOURCE,
            utterances=(LINE,),
            provenance=Asr(
                kind="asr",
                engine="faster-whisper",
                version="test",
                model="Systran/faster-whisper-small.en",
                revision="a" * 40,
                audio_sha256="b" * 64,
                config_sha256="c" * 64,
            ),
        ),
    )
    result = model.model_dump_json().encode()
    table = {"result.json": digest(result), "clip.webm": digest(VIDEO)}
    if wrong in table:
        table[wrong] = "0" * 64
    index = json.dumps(table).encode()
    fields = {"result.json": result, "index": index, "clip.webm": clip}
    if wrong == "missing":
        del fields["clip.webm"]
    payload = json.dumps(
        {k: base64.b64encode(v).decode() for k, v in fields.items()}, separators=(",", ":")
    )
    stamp = digest(index) if wrong != "seal" else "b" * 64
    return f'<div data-seal="{stamp}"></div><script id="payload" type="application/json">{payload}</script>'.encode()


def keys(root: Path, raw: bytes, *, book: bool = False) -> tuple[str, ...]:
    name = ("library-" + digest(raw) if book else "lesson-" + digest(raw)[:16]) + ".html"
    path = root / name
    path.write_bytes(raw)
    return retirement.recording_keys(*retirement.identity(path, retirement.HTML_LIMIT))


def test_lesson_inventory_binds_embedded_video_even_with_correct_filename(tmp_path: Path) -> None:
    assert keys(tmp_path, lesson(VIDEO)) == (SOURCE,)
    with pytest.raises(ValueError):
        keys(tmp_path, lesson(VIDEO[:-1] + b"x"))


@pytest.mark.parametrize("damage", ["clip.webm", "seal", "result.json", "missing"])
def test_reject_unbound_metadata_or_missing_movie(tmp_path: Path, damage: str) -> None:
    with pytest.raises(ValueError):
        keys(tmp_path, lesson(VIDEO, wrong=damage))


def test_refuse_multiple_or_missing_managed_fields(tmp_path: Path) -> None:
    html = lesson(VIDEO)
    for broken in (
        html + html,
        b'<script id="payload" type="application/json"></script>',
        html.replace(b'"index":', b'"other":'),
        html.replace(b'"clip.webm":', b'"clip.webm":"QQ==","clip.webm":'),
        html.replace(b'"index":', b'"index":"AA==","index":'),
    ):
        with pytest.raises(ValueError):
            keys(tmp_path, broken)


def library(raw: bytes, *, canonical: bool = True, bound: bool = True) -> bytes:
    origin = Origin(
        title="Test",
        credit="Generated",
        source=SOURCE,
        proxy=digest(VIDEO),
        length_ms=30000,
        offset_ms=0,
        language="en",
        kind="HUMAN",
        engine=None,
        revision="c" * 64,
    )
    chapter = assemble(origin, (LINE,), ((),), tuple(range(0, 30000, 125)))
    body = Shelf(chapters=(chapter,)).model_dump_json().encode()
    if not canonical:
        body += b" "
    record = b'data-seal="' + (digest(body).encode() if bound else b"f" * 64) + b'"'
    for name, content in [(b"books", body), (b"film-0", raw)]:
        record += (
            b'<script type="application/octet-stream" id="'
            + name
            + b'">'
            + base64.b64encode(content)
            + b"</script>"
        )
    return record


def test_shelf_integrity_for_withdrawal(tmp_path: Path) -> None:
    assert keys(tmp_path, library(VIDEO), book=True) == (SOURCE,)
    for unbound in (
        library(b"wrong"),
        library(VIDEO, canonical=False),
        library(VIDEO, bound=False),
    ):
        with pytest.raises(ValueError):
            keys(tmp_path, unbound, book=True)


def test_inventory_entry_limit_and_replacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for i in range(513):
        (tmp_path / str(i)).touch()
    with pytest.raises(ValueError, match="excessive managed"):
        retirement.names(tmp_path)
    with pytest.raises(ValueError, match="excessive local"):
        session.inventory(tmp_path)

    def replace(path: Path, limit: int) -> bytes:
        data = session.checked_bytes(path, limit)
        temp = path.with_suffix(".next")
        temp.write_bytes(data)
        temp.replace(path)
        return data

    monkeypatch.setattr(retirement, "checked_bytes", replace)
    with pytest.raises(ValueError, match="changed file"):
        retirement.identity(tmp_path / "0", 42)


@pytest.mark.parametrize("name", ["", ".", "..", "../outside", "folder/child", "/no-write"])
def test_exclusive_records_are_single_components(tmp_path: Path, name: str) -> None:
    with pytest.raises(ValueError, match="record name"):
        session.save_new(tmp_path, name, b"test")
    assert not any(tmp_path.iterdir())


def test_partial_media_is_neither_complete_nor_speech_ready(tmp_path: Path) -> None:
    permit = Permit(
        authority="owner",
        local_processing=True,
        public_use=False,
        permission_ref="fixture",
        sha256=SOURCE,
        dish="Synthetic",
        credit="Test",
    )
    session.save_new(tmp_path, "permission.json", permit.model_dump_json().encode())
    source = LocalSource(dish=permit.dish, credit=permit.credit, sha256=SOURCE, end_ms=30000)
    state = session.Prepared(
        version="private-media-v1",
        source=source,
        provider=PROVIDER,
        pending=False,
        hashes=session.inventory(tmp_path),
    )
    session.write_state(tmp_path, state)
    assert session.read_work(tmp_path, permit) == state
    with pytest.raises(ValueError, match="speech has not"):
        session.read_state(tmp_path, permit)
    with pytest.raises(ValueError, match="incomplete local"):
        session.read_state(tmp_path, permit, completed=True)
    alias = tmp_path / "link"
    alias.symlink_to(tmp_path)
    with pytest.raises(ValueError, match="unexpected job link"):
        session.read_work(alias, permit)


@pytest.mark.parametrize(
    "problem", ["invalid", "delimiter", "escaped", "empty", "padding", "large"]
)
def test_reject_ambiguous_video_fields(tmp_path: Path, problem: str) -> None:
    raw = lesson(VIDEO)
    encoded = base64.b64encode(VIDEO)
    cases = {
        "invalid": raw.replace(b'{"result.json"', b'["result.json"'),
        "delimiter": raw.replace(b'","index":', b'";"index":'),
        "escaped": raw.replace(b'"index":', rb'"ind\u0065x":'),
        "empty": raw.replace(encoded, b""),
        "padding": raw.replace(encoded, b"A" * 65534 + b"==AAAA"),
        "large": raw.replace(b'"index":"', b'"index":"' + b"A" * 16384),
    }
    with pytest.raises(ValueError):
        keys(tmp_path, cases[problem])


@pytest.mark.parametrize("operation", ["append", "grow", "truncate", "budget"])
def test_detect_change_after_stat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    import os
    from uuid import uuid4

    from andaaz.allowance import NAME, Allowance, identity

    account = Allowance(tmp_path / "budget")
    if operation == "budget":
        account.begin(identity({"purpose": "fixture"}), uuid4())
        file = account.folder / NAME
    else:
        file = tmp_path / "private"
        file.write_bytes(b"file")
    original = file.stat()
    stat = os.fstat
    checks = 0

    def changed(fd: int) -> os.stat_result:
        nonlocal checks
        current = stat(fd)
        if (current.st_dev, current.st_ino) == (original.st_dev, original.st_ino):
            checks += 1
            if checks == (2 if operation in ("grow", "truncate") else 1):
                file.write_bytes(b"" if operation in ("budget", "truncate") else b"expanded")
        return current

    monkeypatch.setattr(os, "fstat", changed)
    if operation == "append":
        with pytest.raises(ValueError, match="excessive"):
            session.checked_bytes(file, 4)
    elif operation == "budget":
        with pytest.raises(ValueError, match="changed budget"):
            account.entries()
    else:
        with pytest.raises(ValueError, match=r"grew|truncated"):
            session.inventory(tmp_path)
