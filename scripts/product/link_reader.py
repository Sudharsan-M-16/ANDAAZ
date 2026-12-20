"""Build a private development reader from the approved noodle audio and saved ASR."""

import os
import subprocess
from pathlib import Path

from scripts import library

from andaaz.inputs import digest
from andaaz.library import assemble

from .anchor_transfer import inputs, sample
from .language import SpeechStudy
from .link_score import OUT
from .navigation import check
from .ordering import read

FOLDER = Path("artifacts/ultimate/linked")


def main() -> None:
    s = sample("noodles")
    check(OUT, "b1ac622206f315a8e15e7d098ce433e6ae0a811cb9d001f9b5cdad55f27d5a90")
    frozen = read(OUT)["recordings"]["noodles"]["large-v3"]["both"]
    lines, words, meta = inputs(s, SpeechStudy(offline=True, large=True), "large-v3")
    book = next(b for b in library.development() if b.chapter.origin.proxy == s.proxy)
    origin = book.chapter.origin.model_copy(
        update={
            "engine": "Systran/faster-whisper-large-v3",
            "revision": meta["revision"],
            "kind": "DRAFT",
        }
    )
    chapter = assemble(origin, lines, words, s.ticks)
    if (
        chapter.navigation.binding != frozen["index"]
        or chapter.navigation.version != "operations-3"
    ):
        raise ValueError("unexpected reader input")
    code, css = library.reader()
    items = library.inspect_books((library.Book(chapter, book.video),))
    out = library.publish_local(FOLDER, library.encoded(items, code, css))
    print("Verified large-v3 draft from original recording. No new calls.", digest(out), flush=True)
    subprocess.run(["node", "scripts/link-check.mjs", str(out)], timeout=80, check=True)


if __name__ == "__main__":
    os.umask(0o077)
    main()
