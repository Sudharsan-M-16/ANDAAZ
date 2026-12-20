"""Private browser checks with temporary copies, licensed development data and synthetic speech."""

import json
import os
import subprocess
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from scripts import cards, frames, ingest, library, statements
from scripts.product.intake import WORK
from scripts.rc2.media import clip

from andaaz.card_file import assemble
from andaaz.card_review import Review, review
from andaaz.contracts import Utterance
from andaaz.dictation import Choice
from andaaz.inputs import digest
from andaaz.library import Origin
from andaaz.library import assemble as chapter_for
from andaaz.privacy import owner_command
from andaaz.retirement import HTML_LIMIT, identity, recording_keys
from andaaz.statements import derive, transcribed


def check() -> int:
    root = Path.cwd()
    pasta = clip("pasta")
    if any(x.is_symlink() for x in (WORK, *WORK.parents)) or any(
        (WORK / name).resolve() != (root / name).resolve()
        for name in ("scripts", "frontend", "data/sources")
    ):
        raise ValueError("development directory required")
    code, css = library.reader(cards=True)

    def view(video: Path, proof: Review, kind: str) -> None:
        book = library.Book(proof.chapter, video)
        path = library.publish_local(
            library.OUTPUT,
            library.render(
                library.catalog((book,)), library.films((book,)), code, css, proof=proof
            ),
        )
        f, raw = identity(path, HTML_LIMIT)
        if recording_keys(f, raw) != (proof.chapter.origin.source,) or path.stat().st_mode & 0o077:
            raise ValueError("unbound or unprotected copy")
        subprocess.run(
            ["node", str(root / "scripts/card-check.mjs"), str(path), kind], check=True, timeout=150
        )

    choice = Choice(variant="small", hint="auto")
    with chdir(WORK):
        _, permit = ingest.request()
        if (permit.authority, permit.sha256, permit.permission_ref) != (
            "licensed",
            pasta.sha256,
            pasta.review,
        ):
            raise ValueError("unregistered input")
        source, book = statements.selected_book("draft", choice)
        video = book.video.resolve()

    def recheck() -> statements.Input:
        with chdir(root / WORK):
            return statements.load("draft", choice)

    with TemporaryDirectory() as tmp, chdir(tmp):
        Path("data").mkdir()
        Path("data/sources").symlink_to(root / "data/sources", target_is_directory=True)
        evidence, _ = frames.save(source, video, recheck)
        report, _ = cards.save(source, evidence)
        if len(report.cue_cards) != 5 or report.rejections:
            raise ValueError("draft cues changed")
        view(video, review(book.chapter, source.speech, evidence, report), "draft")
        (saved,) = list((cards.HOME / permit.sha256).glob("*.cards.json"))
        altered = json.loads(saved.read_bytes())
        altered["cue_cards"][1]["original_quote"] = "malformed test phrase"
        saved.write_text(json.dumps(altered))
        survivors, _ = cards.save(source, evidence)
        if len(survivors.rejections) != 1 or survivors.rejections[0].cue_id != "c02":
            raise ValueError("failed to isolate changed cue")
        view(video, review(book.chapter, source.speech, evidence, survivors), "isolated")
        test = Path("synthetic.webm")
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=320x180:r=24:d=30",
                "-an",
                "-c:v",
                "libvpx",
                "-deadline",
                "realtime",
                "-cpu-used",
                "8",
                "-threads",
                "2",
                str(test),
            ],
            check=True,
            timeout=50,
        )
        origin = Origin(
            title="Synthetic test only",
            credit="Generated diagnostic pattern",
            source="e" * 64,
            proxy=digest(test),
            length_ms=30000,
            offset_ms=0,
            language="ta-en",
            kind="HUMAN",
            revision="a" * 64,
            engine=None,
        )
        for label, lines in (
            (
                "synthetic",
                (
                    "Two spoons ghee.",
                    "🍲 கொஞ்சம் உப்பு.",
                    "</script><script>throw Error()</script> Wait five minutes.",
                ),
            ),
            ("empty", ("Thank you.",)),
        ):
            speech = tuple(
                Utterance(text=text, start_ms=i * 2000, end_ms=i * 2000 + 1200)
                for i, text in enumerate(lines)
            )
            chapter = chapter_for(
                origin, speech, tuple(() for _ in speech), tuple(range(0, 30000, 125))
            )
            doc = transcribed(chapter)
            cues = derive(doc, "j" + "1" * 32, uuid4())
            view(test, review(chapter, doc, cues, assemble(origin.source, doc, cues)), label)
    print("Private development checks complete. Temporary outputs retired.")
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(owner_command(check))
