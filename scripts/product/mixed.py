"""An approved two-source private replay. Only run may invoke the speech model."""

import os
import resource
import subprocess
import sys
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import dictate, editions, ingest, library, vault
from scripts.product.intake import WORK
from scripts.rc2.media import BASE, clip, fixed, once

from andaaz.dictation import Choice, Response
from andaaz.inputs import digest
from andaaz.local import Permit, inspect_input
from andaaz.media import VIDEO
from andaaz.session import checked_bytes, inventory, private_directory
from andaaz.vault import MAX_PACK

ROOT = Path("artifacts/product/paired-intake")
ASR = Choice(variant="small", hint="auto")


def sandbox(root: Path) -> None:
    with private_directory(root, create=True), private_directory(root / "data", create=True):
        for name in ("docs", "scripts", "frontend", "data/sources"):
            link = root / name
            target = Path(name).resolve()
            if not link.is_symlink():
                link.symlink_to(target, target_is_directory=True)
            if link.resolve() != target:
                raise ValueError("invalid development folder")


def copy_file(source: Path, dest: Path, limit: int = 100_000_000) -> None:
    raw = checked_bytes(source, limit)
    with private_directory(dest.parent, create=True):
        if not dest.exists():
            with dest.open("xb") as f:
                f.write(raw)
        if checked_bytes(dest, limit) != raw:
            raise ValueError("different existing bytes")


def setup() -> library.Collection:
    sandbox(ROOT)
    src = clip("pasta")
    with private_directory(WORK), chdir(WORK):
        _, permit = ingest.request()
        if (permit.authority, permit.sha256, permit.permission_ref) != (
            "licensed",
            src.sha256,
            src.review,
        ):
            raise ValueError("unregistered first clip")
        folder = ingest.verified_job(permit)
        assets = inventory(folder, completed=True)
    for name in [*assets, "integrity.json"]:
        copy_file(WORK / folder / name, ROOT / folder / name)
    name = "eggplant"
    src = clip(name)
    proxy = BASE / name / VIDEO
    expected = fixed(name).identity
    if (
        digest(proxy) != expected.video
        or expected.source != src.sha256
        or src.start != 0
        or src.end != 84000
        or inspect_input(proxy) != src.length
    ):
        raise ValueError("unverified development derivative")
    second = Permit(
        authority="licensed",
        local_processing=True,
        public_use=False,
        permission_ref=src.review,
        sha256=expected.video,
        dish="Maldivian eggplant curry",
        credit=f"{src.title} by {src.creator} · {src.original} · CC BY 3.0 · {src.license_url} · Previously normalized private 0\u201384 s derivative. Resized, transcoded and machine captioned.",
    )
    copy_file(proxy, ROOT / ingest.INBOX / "recording")
    once(ROOT / ingest.INBOX / "permission.json", second.model_dump_json() + "\n")
    doc = library.Collection(
        version="private-collection-1",
        include=(
            library.Selection(permit=permit, reviews=False),
            library.Selection(permit=second, reviews=False, edition="draft", draft=ASR),
        ),
    )
    once(ROOT / library.HOME / "collection.json", doc.model_dump_json() + "\n")
    return doc


def speech(doc: library.Collection, *, run: bool) -> None:
    second = doc.include[1].permit
    with chdir(ROOT):
        doc.confirm()
        if ingest.request()[1] != second:
            raise ValueError("unregistered second clip")
        if run:
            dictate.execute(ASR)
        meta = editions.recorded(second)
        saved = dictate.plan(meta, ASR).saved()
        if not isinstance(saved.result, Response) or saved.slot != 1:
            raise ValueError("no verified first decode")
        chapter = saved.chapter(second)
        print(
            "Development derivative",
            second.sha256,
            "proxy",
            meta.video,
            "request",
            saved.request.key,
            "revision",
            saved.request.revision,
            "config",
            saved.request.config,
            "receipt",
            saved.checksum,
        )
        print(
            "Draft lines",
            len(chapter.quotes),
            "mentions",
            len(chapter.navigation.items),
            "recorded ms",
            saved.result.elapsed_ms,
            "process peak KiB",
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            flush=True,
        )


def replay(doc: library.Collection) -> None:
    with chdir(ROOT):
        a, b = library.selected("collection")
        if (a.chapter.origin.kind, b.chapter.origin.kind) != ("ASR", "DRAFT"):
            raise ValueError("incorrect transcript roles")
        html = library.create("collection")
        first = digest(html)
        backup = vault.save()
        key = digest(backup)
        snapshot, clips = vault.verify(key)
        if len(clips) != 2 or snapshot.shelf.chapters[1].speech != b.chapter.speech:
            raise ValueError("wrong archive")
        print("Local snapshot", key, backup.stat().st_size, "bytes", flush=True)
    with TemporaryDirectory() as folder:
        dest = Path(folder)
        sandbox(dest)
        copy_file(ROOT / backup, dest / backup, MAX_PACK)
        with chdir(dest):
            current = library.HOME / "collection.json"
            if ingest.JOBS.exists() or editions.MANUAL.exists():
                raise ValueError("unexpected working copy")
            changed = doc.model_copy(update={"include": doc.include[::-1]})
            current.write_text(changed.model_dump_json())
            try:
                vault.restore(key)
            except ValueError:
                if library.OUTPUT.exists():
                    raise ValueError("unauthorized output") from None
            else:
                raise ValueError("unexpected restore")
            current.write_text(doc.model_dump_json())
            restored = vault.restore(key)
            if digest(restored) != first:
                raise ValueError("different reader")
            print(
                "Order mismatch refused. Restored both recordings from snapshot alone.",
                first,
                flush=True,
            )
            subprocess.run(
                ["node", "scripts/mixed-check.mjs", str(restored)], check=True, timeout=75
            )


def main() -> None:
    mode = sys.argv[1]
    if mode not in ("run", "check"):
        raise ValueError("unknown mode")
    doc = setup()
    speech(doc, run=mode == "run")
    if mode == "check":
        replay(doc)


if __name__ == "__main__":
    os.umask(0o077)
    main()
