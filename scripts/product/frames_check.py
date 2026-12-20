"""Reproduce private v1 JPEG pairs in a disposable directory on licensed development input."""

import hashlib
import json
import os
import zipfile
from collections import Counter
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import cards, frames, ingest, statements
from scripts.product.intake import WORK
from scripts.rc2.media import clip

from andaaz.dictation import Choice
from andaaz.frame_grid import selected
from andaaz.privacy import owner_command
from andaaz.stills import DISPLAY, MODEL, split_jpegs
from andaaz.v1 import Candidates, parse


def inspect(file: Path, expected: Candidates) -> None:
    prefix = f"private/{expected.job_id}/{expected.run_id}"
    keys = {f"{prefix}/candidates.json", f"{prefix}/inspection.json"}
    with zipfile.ZipFile(file) as bundle:
        if parse("candidates", bundle.read(f"{prefix}/candidates.json")) != expected:
            raise ValueError("wrong candidate export")
        info = json.loads(bundle.read(f"{prefix}/inspection.json"))
        for c in expected.cues:
            status, eligible = selected(c)
            if c.explicit_amounts or info["cues"][c.cue_id] != {
                "status": status,
                "eligible": list(eligible),
            }:
                raise ValueError("unexpected draft information")
            for f in c.candidate_frames:
                a = f"{prefix}/display/{f.display_asset_id}.jpg"
                b = f"{prefix}/model/{f.frame_id}.jpg"
                if b != f.storage_key or f.sha256 == f.model_sha256:
                    raise ValueError("rendition linkage mismatch")
                for name, sha, size in [(a, f.sha256, DISPLAY), (b, f.model_sha256, MODEL)]:
                    keys.add(name)
                    data = bundle.read(name)
                    if hashlib.sha256(data).hexdigest() != sha:
                        raise ValueError("changed JPEG")
                    split_jpegs(data, (f.timestamp_ms,), size)
        if sorted(keys) != sorted(bundle.namelist()):
            raise ValueError("unbound assets")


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
        source, path = statements.context("draft", choice)
        video = path.resolve()

        def recheck() -> statements.Input:
            with chdir(root / WORK):
                return statements.load("draft", choice)

        with TemporaryDirectory() as tmp, chdir(tmp):
            Path("data").mkdir()
            Path("data/sources").symlink_to(root / "data/sources", target_is_directory=True)
            first, fresh = frames.save(source, video, recheck)
            second, again = frames.save(source, video, recheck)
            if (
                not fresh
                or again
                or first != second
                or len(first.cues) != 5
                or not source.automated
            ):
                raise ValueError("inconsistent candidate run")
            (pack,) = (frames.HOME / permit.sha256).glob("*.zip")
            inspect(pack, first)
            view, created = cards.save(source, first)
            other, created_again = cards.save(source, second)
            if (
                not created
                or created_again
                or other != view
                or len(view.cue_cards) != 5
                or view.rejections
                or any(
                    c.explicit_amounts
                    or c.selected_frame_id
                    or c.provider
                    or c.observable_state
                    or c.translation
                    for c in view.cue_cards
                )
            ):
                raise ValueError("unverified card or measurement")
            print("5 attributed draft cards · matching independent replay · no invented visuals")
            counts = Counter(selected(c)[0] for c in first.cues)
            pairs = sum(len(c.candidate_frames) for c in first.cues)
            if not 1 <= pairs <= 30:
                raise ValueError("expected visual candidates")
            print("Licensed development pasta · small auto · 5 draft cues · identical replay")
            print(
                pairs,
                "display/model pairs ·",
                pack.stat().st_size,
                "bytes ·",
                dict(sorted(counts.items())),
            )
            print("0 visual claims · 0 model calls · 0 structured measurements")
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(owner_command(check))
