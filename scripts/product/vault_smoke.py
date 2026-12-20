"""Exercise restore after loss of working storage, only in disposable development copies."""

import os
import subprocess
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import ingest, library, vault
from scripts.product.intake import WORK
from scripts.rc2.media import clip

from andaaz.inputs import digest
from andaaz.session import checked_bytes, inventory


def main() -> None:
    source = clip("pasta")
    if any(p.is_symlink() for p in (WORK, *WORK.parents)) or any(
        (WORK / name).resolve() != Path(name).resolve()
        for name in ("scripts", "frontend", "data/sources")
    ):
        raise ValueError("unsafe development folder")
    with chdir(WORK):
        _, permit = ingest.request()
        if (permit.authority, permit.sha256, permit.permission_ref) != (
            "licensed",
            source.sha256,
            source.review,
        ):
            raise ValueError("unapproved trial")
        folder = ingest.verified_job(permit)
        files = inventory(folder, completed=True)
    with TemporaryDirectory() as temp:
        root = Path(temp)
        for name in ("frontend", "scripts", "docs", "data/sources", "models"):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(Path(name).resolve(), target_is_directory=True)
        dest = root / folder
        dest.mkdir(mode=0o700, parents=True)
        for asset in [*files, "integrity.json"]:
            copy = dest / asset
            copy.write_bytes(checked_bytes(WORK / folder / asset, 100_000_000))
            if asset in files and digest(copy) != files[asset]:
                raise ValueError("sandbox copy mismatch")
        with chdir(root):
            doc = library.Collection(
                version="private-collection-1",
                include=(library.Selection(permit=permit, reviews=False),),
            )
            (library.HOME / "collection.json").write_text(doc.model_dump_json())
            first = library.create("collection")
            before = digest(first)
            pack = vault.save()
            key = digest(pack)
            if vault.save() != pack:
                raise ValueError("not deterministic")
            folder.rename(root / "unavailable")
            first.rename(root / "baseline")
            restored = vault.restore(key)
            if digest(restored) != before:
                raise ValueError("changed playback on restore")
            subprocess.run(
                ["node", "scripts/library-check.mjs", str(restored), "current"],
                timeout=120,
                check=True,
            )
            print("Restored from data only", key, pack.stat().st_size, "bytes")
            print("Exact offline reader SHA-256", before)
            with pack.open("ab") as f:
                f.write(b"test-only corruption")
            try:
                vault.restore(key)
            except ValueError:
                print("Corrupted backup refused. Original study and owner files untouched.")
            else:
                raise ValueError("accepted damaged backup")


if __name__ == "__main__":
    os.umask(0o077)
    main()
