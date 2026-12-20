"""One previously authorized development source. The check path cannot call a model."""

import os
import resource
import subprocess
import sys
from pathlib import Path

from scripts import dictate, editions, ingest, library
from scripts.product.intake import WORK
from scripts.rc2.media import clip

from andaaz.dictation import Choice, Response
from andaaz.inputs import digest


def smoke(mode: str) -> None:
    if mode not in {"run", "check"}:
        raise ValueError("unknown command")
    source = clip("pasta")
    if any(p.is_symlink() for p in (WORK, *WORK.parents)) or any(
        (WORK / name).resolve() != Path(name).resolve()
        for name in ("scripts", "frontend", "data/sources")
    ):
        raise ValueError("unsafe development work area")
    os.chdir(WORK)
    path, permit = ingest.request()
    if (permit.authority, permit.sha256, permit.permission_ref) != (
        "licensed",
        source.sha256,
        source.review,
    ):
        raise ValueError("unregistered development source")
    choice = Choice(variant="small", hint="auto")
    if mode == "run":
        dictate.execute(choice)
    meta = editions.recorded(permit)
    db = dictate.plan(meta, choice)
    row = db.saved()
    if not isinstance(row.result, Response) or row.slot != 1 or meta.end_ms != 59125:
        raise ValueError("invalid execution")
    original = library.private(permit, False)
    book = editions.project(permit, draft=choice).book()
    if original.chapter.origin.proxy != meta.video or row.chapter(permit) != book.chapter:
        raise ValueError("different clocks")
    for item in (original, book):
        chapter = item.chapter
        print(
            chapter.origin.kind,
            len(chapter.quotes),
            "lines",
            sum(len(q.words) for q in chapter.quotes),
            "clocks",
            len(chapter.navigation.items),
            "mentions",
        )
    print("Source", permit.sha256, "proxy", meta.video, "audio", meta.audio)
    print(
        "Request",
        db.request.key,
        "config",
        db.request.config,
        "receipt",
        row.checksum,
        "RSS KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    if digest(path) != source.sha256:
        raise ValueError("source changed")
    if mode == "check":

        def forbid() -> Response:
            raise AssertionError("unexpected new call")

        if db.run(forbid) != (row, False):
            raise ValueError("changed replay")
        code, css = library.reader()
        file = library.publish_local(library.OUTPUT, library.encoded((book,), code, css))
        if library.publish_local(library.OUTPUT, library.encoded((book,), code, css)) != file:
            raise ValueError("different archive")
        print("Replayed receipt and repeated archive", digest(file), flush=True)
        subprocess.run(["node", "scripts/draft-check.mjs", str(file)], timeout=55, check=True)


if __name__ == "__main__":
    os.umask(0o077)
    smoke(sys.argv[1])
