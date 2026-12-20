"""Private playback backups are bound to each permission and a trusted external checksum."""

import hashlib
import json
import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from andaaz.cache import fingerprint
from andaaz.contracts import Utterance
from andaaz.library import Chapter, Origin, Shelf, assemble
from andaaz.local import Permit
from andaaz.vault import MAGIC, MAX_INDEX, encode, unpack

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts import library, vault


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def demo() -> tuple[library.Collection, Shelf, list[bytes]]:
    documents: list[library.Selection] = []
    data = [b"one-private-test", b"two-private-test"]
    chapters: list[Chapter] = []
    for i, raw in enumerate(data):
        permit = Permit(
            authority="owner",
            local_processing=True,
            public_use=False,
            permission_ref="test-only secret justification",
            sha256=sha(str(i).encode()),
            dish="Test",
            credit="Test only",
        )
        documents.append(library.Selection(permit=permit, edition="manual", reviews=False))
        o = Origin(
            title=permit.dish,
            credit=permit.credit,
            source=permit.sha256,
            proxy=sha(raw),
            length_ms=30000,
            offset_ms=0,
            language="en",
            kind="NOTES",
            revision="a" * 64,
            engine=None,
        )
        q = Utterance(start_ms=2000, end_ms=3000, text="</script> is never executable")
        chapters.append(assemble(o, (q,), ((),), tuple(range(0, 30000, 125))))
    return (
        library.Collection(version="private-collection-1", include=tuple(documents)),
        Shelf(chapters=tuple(chapters)),
        data,
    )


def pack() -> bytes:
    d, shelf, data = demo()
    return b"".join(encode(shelf, vault.grants(d), iter(data), fingerprint(d.model_dump())))


def test_collection_rejects_ambiguous_sources_before_copy() -> None:
    doc, _, _ = demo()
    first = doc.include[0]
    with pytest.raises(ValueError, match="duplicate"):
        library.Collection(version=doc.version, include=(first, first))
    for raw in (
        {"edition": "draft"},
        {"edition": "draft", "reviews": True, "draft": {"variant": "small", "hint": "auto"}},
        {"edition": "manual", "reviews": True},
        {"edition": "original", "draft": {"variant": "small", "hint": "auto"}},
    ):
        with pytest.raises(ValueError):
            library.Selection.model_validate_json(json.dumps(first.model_dump() | raw))


@pytest.mark.parametrize("mode", ["read", "pack", "restore"])
def test_last_byte_permission_change_leaves_no_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    sources = Path("data/sources").resolve()
    monkeypatch.chdir(tmp_path)
    library.HOME.mkdir(mode=0o700, parents=True)
    Path("data/sources").symlink_to(sources, target_is_directory=True)
    doc, shelf, data = demo()
    choice = library.HOME / "collection.json"
    choice.write_text(doc.model_dump_json())
    books = tuple(library.Book(c, Path("unused")) for c in shelf.chapters)

    def selected(_: str) -> Iterator[library.Book]:
        return iter(books)

    monkeypatch.setattr(library, "selected", selected)
    monkeypatch.setattr(library, "reader", lambda: ("ok()", "p{}"))

    def change_permission() -> None:
        choice.write_text(doc.model_dump_json().replace("test-only", "changed"))

    def during_write(_: tuple[library.Book, ...]) -> Iterator[bytes]:
        yield from data
        change_permission()

    monkeypatch.setattr(library, "films", during_write)
    if mode == "restore":
        raw = pack()
        vault.BACKUPS.mkdir(mode=0o700)
        path = vault.destination(sha(raw))
        path.write_bytes(raw)
        path.chmod(0o600)
        render = library.render

        def during_restore(
            shelf: Shelf, clips: Iterator[bytes], code: str, css: str
        ) -> Iterator[bytes]:
            yield from render(shelf, clips, code, css)
            change_permission()

        monkeypatch.setattr(library, "render", during_restore)
    with pytest.raises(ValueError, match="selection"):
        if mode == "read":
            library.create("collection")
        elif mode == "restore":
            vault.restore(sha(pack()))
        else:
            vault.save()
    assert "changed" in choice.read_text()
    target = vault.BACKUPS if mode == "pack" else library.OUTPUT
    assert {p.name for p in target.iterdir()} <= {".lock"}


def test_two_clips_order_selection_and_omissions() -> None:
    doc, shelf, data = demo()
    raw = pack()
    manifest, clips = unpack(raw, sha(raw))
    manifest.allows(vault.grants(doc))
    assert tuple(data) == clips and shelf == manifest.shelf
    assert b"test-only secret justification" not in raw
    assert b"</script> is never executable" not in b"".join(
        library.render(shelf, iter(clips), "ok()", "p{}")
    )
    for values in [data[::-1], data[:1], [*data, b"trailing"]]:
        with pytest.raises(ValueError):
            list(encode(shelf, vault.grants(doc), iter(values), manifest.selection))
    with pytest.raises(ValueError):
        manifest.allows(vault.grants(doc)[::-1])
    with pytest.raises(ValueError):
        list(encode(shelf, vault.grants(doc)[::-1], iter(data), manifest.selection))


@settings(max_examples=25)
@given(st.integers(min_value=0, max_value=99999), st.integers(min_value=1, max_value=255))
def test_any_one_byte_change_is_detected(i: int, b: int) -> None:
    content = pack()
    corrupt = bytearray(content)
    corrupt[i % len(content)] ^= b
    with pytest.raises(ValueError):
        unpack(bytes(corrupt), sha(content))


def test_inner_guards_even_if_external_digest_is_recalculated() -> None:
    data = pack()
    n = len(MAGIC)
    start = n + 4
    end = start + int.from_bytes(data[n:start])

    def modified(payload: bytes) -> bytes:
        return MAGIC + len(payload).to_bytes(4) + payload + data[end:]

    for damaged in (
        b"wrong",
        data[:3],
        data[:-1],
        data + b"more",
        MAGIC + (MAX_INDEX + 1).to_bytes(4),
        modified(data[start:end] + b" "),
        modified(b'{"shelf":{},' + data[start + 1 : end]),
        modified(data[start:end].replace(b"executable", b"unsafe")),
        data[:-2] + b"!!",
    ):
        with pytest.raises(ValueError):
            unpack(damaged, sha(damaged))


def test_restore_with_authorization_damage_and_link_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sources = Path("data/sources").resolve()
    monkeypatch.chdir(tmp_path)
    doc, shelf, data = demo()
    library.HOME.mkdir(mode=0o700, parents=True)
    Path("data/sources").symlink_to(sources, target_is_directory=True)
    choice = library.HOME / "collection.json"
    choice.write_text(doc.model_dump_json())
    files = [tmp_path / f"movie-{i}" for i in range(2)]
    for file, raw in zip(files, data, strict=True):
        file.write_bytes(raw)
    books = tuple(library.Book(c, p) for c, p in zip(shelf.chapters, files, strict=True))

    def selected(_: str) -> Iterator[library.Book]:
        return iter(books)

    monkeypatch.setattr(library, "selected", selected)
    monkeypatch.setattr(library, "reader", lambda: ("ok()", "p{}"))
    saved = vault.save()
    assert vault.save() == saved and not saved.stat().st_mode & 0o077
    key = sha(saved.read_bytes())
    assert vault.destination(key) == saved
    for path in files:
        path.rename(path.with_suffix(".gone"))
    for name in ("../name", "upper", key.upper(), "0" * 63, "/" + key):
        with pytest.raises(ValueError):
            vault.destination(name)
    choice.write_text(doc.model_dump_json().replace("test-only", "stale"))
    with pytest.raises(ValueError):
        vault.restore(key)
    assert not library.OUTPUT.exists()
    choice.write_text(doc.model_dump_json())
    restored = vault.restore(key)
    assert (
        restored == vault.restore(key)
        and restored.name == "library-" + sha(restored.read_bytes()) + ".html"
    )
    assert b"test-only secret justification" not in restored.read_bytes()
    restored.write_bytes(b"separate owner content")
    with pytest.raises(ValueError):
        vault.restore(key)
    assert restored.read_bytes() == b"separate owner content"
    temp = tmp_path / "copy"
    os.link(saved, temp)
    with pytest.raises(ValueError):
        vault.verify(key)
    temp.unlink()
    saved.chmod(0o644)
    with pytest.raises(ValueError):
        vault.verify(key)
    saved.chmod(0o600)
    saved.rename(temp)
    saved.symlink_to(temp)
    with pytest.raises((ValueError, OSError)):
        vault.verify(key)
    saved.unlink()
    saved.write_bytes(b"damaged")
    saved.chmod(0o600)
    with pytest.raises(ValueError, match="untrusted"):
        vault.verify(key)
    choice.write_text(json.dumps({"include": []}))
    with pytest.raises(ValueError):
        vault.selection()
