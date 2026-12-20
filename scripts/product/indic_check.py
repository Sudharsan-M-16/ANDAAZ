"""Opt-in pipeline and offline reader check on two composed read-speech clips."""

import os
import shutil
import subprocess
import sys
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import numpy as np
from scripts import dictate, editions, ingest, statements
from scripts.product import ctc_assets, ctc_trial
from scripts.product.mixed import sandbox
from scripts.product.navigation import check

from andaaz.dictation import Choice, Response
from andaaz.inputs import digest
from andaaz.local import Permit
from andaaz.session import checked_bytes, private_directory

HOME = Path("artifacts/product/indic-check")
LOCK = "7f83fe0a7daccf2c3d11901d1192d4598539e89d7c2deeb7d74663c8146ed17f"
type Lang = Literal["ta", "hi"]


def setup(root: Path, lang: Lang) -> None:
    sandbox(root)
    link = root / ".venv"
    if not link.is_symlink():
        link.symlink_to(Path(".venv").resolve(), target_is_directory=True)
    if link.resolve() != Path(".venv").resolve():
        raise ValueError("wrong interpreter")
    for rel in (Path(lang) / "model.onnx", Path("tokens.json")):
        src = ctc_assets.ROOT / rel
        dst = root / src
        with private_directory(dst.parent, create=True):
            if not dst.exists():
                with src.open("rb") as original, dst.open("xb") as copy:
                    shutil.copyfileobj(original, copy)
            check(dst, digest(src))


def compose(lang: Lang, population: list[ctc_trial.Sample]) -> tuple[Permit, list[tuple[int, int]]]:
    # Fixed ordering, no selection based on ASR quality. The slate carries no visual evidence.
    gap = 32_000
    parts = [bytes(gap * 2)]
    regions: list[tuple[int, int]] = []
    n = gap
    for _, _, audio in population[:3]:
        regions.append((n // 16, (n + len(audio) + 15) // 16))
        n += len(audio) + gap
        parts.extend(
            (np.rint(audio * 32768).clip(-32768, 32767).astype("<i2").tobytes(), bytes(gap * 2))
        )
    full = max(32, (n + 15999) // 16000)
    parts.append(bytes((full * 16_000 - n) * 2))
    with TemporaryDirectory() as temporary:
        path = Path(temporary) / "slate.mov"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-f",
                "s16le",
                "-ar",
                "16000",
                "-ac",
                "1",
                "-i",
                "pipe:0",
                "-f",
                "lavfi",
                "-i",
                f"color=c=black:size=320x180:rate=24:duration={full}",
                "-map",
                "1:v",
                "-map",
                "0:a",
                "-threads",
                "1",
                "-c:v",
                "libx264",
                "-c:a",
                "pcm_s16le",
                "-fflags",
                "+bitexact",
                str(path),
            ],
            input=b"".join(parts),
            check=True,
            timeout=45,
        )
        permit = Permit(
            authority="licensed",
            local_processing=True,
            public_use=False,
            permission_ref="FLEURS dev CC BY 4.0 · ctc-protocol.md",
            sha256=digest(path),
            dish=f"Read speech test · {lang}",
            credit="Conneau et al. · Google FLEURS · CC BY 4.0 · three excerpts with gaps and blank slate",
        )
        with private_directory(ingest.INBOX, create=True):
            for name, raw in (
                ("recording", path.read_bytes()),
                ("permission.json", permit.model_dump_json().encode()),
            ):
                dest = ingest.INBOX / name
                if not dest.exists():
                    with dest.open("xb") as output:
                        output.write(raw)
                if checked_bytes(dest, 8_000_000) != raw:
                    raise ValueError("different development inputs")
    return permit, regions


def verify(lang: Lang, permit: Permit, regions: list[tuple[int, int]], *, run: bool) -> None:
    source, expected = ingest.request()
    if expected != permit:
        raise ValueError("wrong development material")
    choice = Choice(variant="indic", hint=lang)
    if run:
        dictate.execute(choice)
    meta = editions.recorded(permit)
    draft = dictate.plan(meta, choice)
    receipt = draft.saved()
    if not isinstance(receipt.result, Response) or receipt.slot != 1:
        raise ValueError("missing draft")
    p = editions.project(permit, draft=choice)
    ch = p.book().chapter
    if (
        receipt.chapter(permit) != ch
        or ch.origin.kind != "DRAFT"
        or any(q.words for q in ch.quotes)
    ):
        raise ValueError("incorrect attribution")
    times = [(q.line.start_ms, q.line.end_ms) for q in ch.quotes]
    hits = [
        [i for i, (a, b) in enumerate(regions) if start < b and end > a] for start, end in times
    ]
    if any(len(h) != 1 for h in hits) or {h[0] for h in hits} != {0, 1, 2}:
        raise ValueError("a silent gap captured a line or a source sentence was missed")

    def load() -> statements.Input:
        return statements.load("draft", choice)

    entry = load()
    cues, _ = statements.save(entry, load)
    if (
        not entry.automated
        or any(s.words or not s.uncertain() for s in entry.speech.segments)
        or any(cue.explicit_amounts for cue in cues.cues)
    ):
        raise ValueError("wrong claim support")
    print(
        lang,
        "3/3 source regions",
        len(times),
        "lines",
        len(cues.cues),
        "cues, no measurements",
        receipt.checksum,
        flush=True,
    )
    if not run:

        def forbid() -> Response:
            raise AssertionError("unexpected new decode")

        if draft.run(forbid) != (receipt, False):
            raise ValueError("draft replay changed")
        file = editions.render(source, p)
        subprocess.run(
            [
                "node",
                "scripts/indic-check.mjs",
                str(file),
                lang,
                ",".join(str(a) for a, _ in times),
            ],
            check=True,
            timeout=90,
        )
        print("Offline replay", digest(file), flush=True)


def main(mode: str) -> None:
    os.umask(0o077)
    if mode not in ("run", "check"):
        raise ValueError("unknown mode")
    check(ctc_trial.LOCK, LOCK)
    controls = ctc_trial.inputs(freeze=False)
    for lang in ("ta", "hi"):
        root = HOME / lang
        if mode == "run":
            setup(root, lang)
        with private_directory(root), chdir(root):
            permit, regions = compose(lang, controls[lang][0])
            verify(lang, permit, regions, run=mode == "run")


if __name__ == "__main__":
    main(sys.argv[1])
