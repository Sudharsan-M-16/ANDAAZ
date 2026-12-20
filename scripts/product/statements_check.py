"""Replay cached, licensed speech on a disposable workspace, without inference."""

import os
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import ingest, statements
from scripts.product.intake import WORK
from scripts.rc2.media import clip

from andaaz.dictation import Choice
from andaaz.privacy import owner_command


def check() -> int:
    pasta = clip("pasta")
    root = Path.cwd()
    if any(p.is_symlink() for p in (WORK, *WORK.parents)) or any(
        (WORK / name).resolve() != (root / name).resolve()
        for name in ("scripts", "frontend", "data/sources")
    ):
        raise ValueError("unsafe development work area")
    with chdir(WORK):
        _, permit = ingest.request()
        if (permit.authority, permit.sha256, permit.permission_ref) != (
            "licensed",
            pasta.sha256,
            pasta.review,
        ):
            raise ValueError("unregistered input")
        choice = Choice(variant="small", hint="auto")
        source = statements.load("draft", choice)
        doc = source.speech
        if (
            not source.automated
            or not doc.segments
            or doc.runtime_ms < 1
            or doc.duration_ms != 59125
        ):
            raise ValueError("missing original draft")

        def recheck() -> statements.Input:
            with chdir(root / WORK):
                return statements.load("draft", choice)

        with TemporaryDirectory() as tmp, chdir(tmp):
            Path("data").mkdir()
            Path("data/sources").symlink_to(root / "data/sources", target_is_directory=True)
            first, fresh = statements.save(source, recheck)
            second, again = statements.save(source, recheck)
            if not fresh or again or first != second or any(c.explicit_amounts for c in first.cues):
                raise ValueError("incorrect statement replay")
            print("Development pasta · cached small auto · 0 inference calls")
            print(
                len(doc.segments),
                "segments ·",
                sum(len(s.words) for s in doc.segments),
                "word spans ·",
                len(first.cues),
                "cues ·",
                first.truncated_cues,
                "omitted · 0 draft amounts · identical replay",
            )
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(owner_command(check))
