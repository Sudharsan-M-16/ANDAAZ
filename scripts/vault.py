"""Owner commands for verified playback backup and restore. No cloud or inference."""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from scripts import library

from andaaz.cache import fingerprint
from andaaz.library import Shelf
from andaaz.local import Permit
from andaaz.session import checked_bytes, lock_job, private_directory
from andaaz.vault import MAX_PACK, Manifest, encode, unpack

BACKUPS = library.HOME / "backups"


def selection() -> library.Collection:
    return library.Collection.read()


def grants(doc: library.Collection) -> tuple[Permit, ...]:
    return tuple(entry.permit for entry in doc.include)


def check(doc: library.Collection, shelf: Shelf) -> None:
    for target, chapter in zip(doc.include, shelf.chapters, strict=True):
        if chapter.decisions and not target.reviews:
            raise ValueError("unexpected owner decisions")
        if (chapter.replays or chapter.observations) and target.edition == "original":
            raise ValueError("unexpected owner timestamps or observations")
        kind = chapter.origin.kind
        if kind == "DRAFT" and (target.edition != "draft" or target.draft is None):
            raise ValueError("unexpected draft")
        if target.edition == "original" and kind != "ASR":
            raise ValueError("expected original speech")


def reconfirm(doc: library.Collection, manifest: Manifest) -> None:
    if fingerprint(doc.model_dump()) != manifest.selection:
        raise ValueError("changed playback selection")
    manifest.allows(grants(doc))
    check(doc, manifest.shelf)


def destination(key: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{64}", key):
        raise ValueError("use a complete digest")
    return BACKUPS / f"library-{key}.andaaz"


def save() -> Path:
    doc = selection()
    with private_directory(BACKUPS, create=True):
        pass
    with lock_job(BACKUPS):
        originals = tuple(library.selected("collection"))
        doc.confirm()
        books = library.inspect_books(originals)
        shelf = library.catalog(books)
        check(doc, shelf)
        if doc != selection():
            raise ValueError("selection changed")
        out = library.publish_local(
            BACKUPS,
            encode(shelf, grants(doc), library.films(books), fingerprint(doc.model_dump())),
            backup=True,
            confirm=lambda: library.guard("collection", originals, doc),
        )
        manifest, _ = verify(out.stem.removeprefix("library-"))
        if manifest.shelf != shelf:
            raise ValueError("snapshot mismatch")
        return out


def verify(key: str) -> tuple[Manifest, tuple[bytes, ...]]:
    path = destination(key)
    if path.stat(follow_symlinks=False).st_mode & 0o077:
        raise ValueError("exposed backup")
    data = checked_bytes(path, MAX_PACK)
    manifest, movies = unpack(data, key)
    doc = selection()
    reconfirm(doc, manifest)
    return manifest, movies


def restore(key: str) -> Path:
    with lock_job(BACKUPS):
        manifest, movies = verify(key)
        code, css = library.reader()
        with private_directory(library.OUTPUT, create=True):
            pass
        with lock_job(library.OUTPUT):
            doc = selection()
            reconfirm(doc, manifest)
            return library.publish_local(
                library.OUTPUT,
                library.render(manifest.shelf, iter(movies), code, css),
                confirm=doc.confirm,
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("pack", "verify", "restore"))
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.mode == "pack":
            path = save()
            print("Playback backup", path)
            print("Save this SHA-256 separately", path.stem.removeprefix("library-"))
        else:
            key = input("Enter the digest from the trusted original receipt > ").strip()
            if args.mode == "verify":
                manifest, clips = verify(key)
                print(
                    "Verified",
                    len(clips),
                    "clips and",
                    sum(len(ch.quotes) for ch in manifest.shelf.chapters),
                    "timed lines.",
                )
            else:
                print("Restored private playback snapshot", restore(key))
    except (
        ValueError,
        OSError,
        EOFError,
        OverflowError,
        RecursionError,
        subprocess.SubprocessError,
    ):
        print(
            "Backup check stopped. Verify local permissions, selection, full receipt and integrity.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    from andaaz.privacy import owner_command

    raise SystemExit(owner_command(main))
