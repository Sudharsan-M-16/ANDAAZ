"""Test-only owner operations on a temporary licensed pasta copy. Never evaluation data."""

import os
import subprocess
import sys
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import editions, ingest, library, vault
from scripts.product.intake import WORK
from scripts.product.mixed import copy_file, sandbox
from scripts.rc2.media import clip

from andaaz.inputs import digest
from andaaz.session import inventory, private_directory


def invoke(command: str, fields: list[str], expected: int = 0) -> None:
    answer = subprocess.run(
        [sys.executable, "-m", "scripts.editions", command],
        input="\n".join([*fields, "Disposable test only"]) + "\n",
        text=True,
        timeout=30,
        capture_output=True,
    )
    if answer.returncode != expected or (
        not expected and "Verified owner revision" not in answer.stdout
    ):
        raise ValueError(f"edition {command} failed, exit {answer.returncode}")


def main() -> None:
    source = clip("pasta")
    with private_directory(WORK), chdir(WORK):
        _, permit = ingest.request()
        if (permit.authority, permit.sha256, permit.permission_ref) != (
            "licensed",
            source.sha256,
            source.review,
        ):
            raise ValueError("unregistered clip")
        job = ingest.verified_job(permit)
        assets = inventory(job, completed=True)
    with TemporaryDirectory() as temp:
        root = Path(temp)
        sandbox(root)
        for name in [*assets, "integrity.json"]:
            copy_file(WORK / job / name, root / job / name)
        for name in ["recording", "permission.json"]:
            copy_file(WORK / ingest.INBOX / name, root / ingest.INBOX / name)
        with chdir(root):
            project = editions.project(permit)
            original = project.book().chapter
            if original.navigation.items[2].window.times != (
                8250,
                9875,
                10500,
                11125,
                12875,
                16250,
            ):
                raise ValueError("unreviewed positions")
            invoke("observe", ["3", "6 1"], 2)
            invoke("observe", ["3", "1 5", "tool", "done"], 2)
            if project.edits.read():
                raise ValueError("invalid work was committed")
            # Reviewed by the coding assistant for this test. No independent annotations.
            invoke("observe", ["1", "1 3", "unknown", "unknown"])
            invoke("observe", ["2", "inconclusive"])
            invoke("observe", ["3", "1 5 6", "tool", "stream", "pieces"])
            current = project.book().chapter
            if len(current.observations) != 3 or current.speech != original.speech:
                raise ValueError("owner workflow")
            try:
                vault.check(
                    library.Collection(
                        version="private-collection-1",
                        include=(library.Selection(permit=permit, reviews=False),),
                    ),
                    library.catalog((project.book(),)),
                )
            except ValueError as e:
                if "unexpected owner" not in str(e):
                    raise
            else:
                raise ValueError("observations leaked to original")
            doc = library.Collection(
                version="private-collection-1",
                include=(library.Selection(permit=permit, reviews=False, edition="amended"),),
            )
            (library.HOME / "collection.json").write_text(doc.model_dump_json())
            path = library.create("collection")
            before = digest(path)
            pack = vault.save()
            old = path.with_name("test-only.html")
            path.rename(old)
            restored = vault.restore(digest(pack))
            if digest(restored) != before:
                raise ValueError("different playback on restore")
            print(
                "Disposable pasta edits. Rejected reverse order and free text. Original clean. Exact v3 snapshot restore.",
                flush=True,
            )
            subprocess.run(
                ["node", "scripts/observe-check.mjs", str(restored)], timeout=105, check=True
            )
            invoke("withdraw", [])
            if project.book().chapter.observations != current.observations[:2]:
                raise ValueError("bad withdrawal")
            print(
                "Verified an independent withdrawal in disposable storage. No new ASR or visual inference."
            )


if __name__ == "__main__":
    os.umask(0o077)
    main()
