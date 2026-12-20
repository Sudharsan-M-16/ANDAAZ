"""One English hint intervention. Keep both consented transcripts private."""

import os
import re
import resource
import string
import subprocess
import sys
from contextlib import chdir
from pathlib import Path
from time import perf_counter

from scripts import dictate, editions, ingest
from scripts.product.events import Sample, counts, sample
from scripts.product.intake import WORK
from scripts.product.mixed import copy_file, sandbox
from scripts.product.navigation import check
from scripts.rc2.media import clip

from andaaz.dictation import Choice, Receipt, Response
from andaaz.inputs import digest
from andaaz.local import Permit
from andaaz.session import inventory

ROOT = Path("artifacts/product/import-pasta")
PROTOCOL = "997dcb8fc633b84e59c2c227c3e2d99e3bd55437673b16bc25efe807979e7e9d"
CONTROL = "6260b327c0c22ccd8551d4e0f4652eafca746e29d411e3f241c50a1b2af8b9ef"
AUTO = Choice(variant="small", hint="auto")
EN = Choice(variant="small", hint="en")


def evaluate(source: Sample, permit: Permit, row: Receipt) -> Response:
    if not isinstance(row.result, Response) or row.slot != 1:
        raise ValueError("no first attempt")
    chapter = row.chapter(permit)
    if chapter.origin.title != permit.dish or chapter.origin.language != "en":
        raise ValueError("title or language mismatch")
    original = [
        w.text.strip().strip(string.punctuation).lower() for group in source.clocks for w in group
    ]
    events = [o.event for o in chapter.navigation.items]
    found: set[int] = set()
    pairs: list[int | None] = []
    for ref, group in zip(source.refs, source.groups, strict=True):
        terms = {original[i] for i in group}
        event = next(
            (
                i
                for i, e in enumerate(events)
                if i not in found
                and e.term.lower() in terms
                and e.at_ms < ref.end
                and e.end_ms > ref.start
            ),
            None,
        )
        pairs.append(event)
        if event is not None:
            found.add(event)
    print(
        row.request.hint,
        "lines",
        len(chapter.quotes),
        "clocks",
        sum(len(q.words) for q in chapter.quotes),
        "/",
        sum(len(s.words) for s in row.result.segments),
        "setup+decode ms",
        row.result.elapsed_ms,
    )
    print(
        "Provisional terms",
        counts(len(found), len(events), len(source.refs)),
        pairs,
        "extra indices",
        sorted(set(range(len(events))) - found),
    )
    return row.result


def exercise(*, run: bool) -> None:
    check(Path("docs/evaluation/product/import-protocol.md"), PROTOCOL)
    original = clip("pasta")
    s = sample("pasta")
    sandbox(ROOT)
    with chdir(WORK):
        path, permit = ingest.request()
        if (permit.authority, permit.sha256, permit.permission_ref) != (
            "licensed",
            original.sha256,
            original.review,
        ):
            raise ValueError("unapproved development input")
        meta = editions.recorded(permit)
        control = dictate.plan(meta, AUTO).saved()
        if control.checksum != CONTROL or meta.end_ms != 59125:
            raise ValueError("wrong control")
        assets = inventory(editions.MANUAL / permit.sha256)
        args = [
            sys.executable,
            "-m",
            "scripts.add_clip",
            "--recording",
            str(path.resolve()),
            "--permission",
            str((ingest.INBOX / "permission.json").resolve()),
            "--language",
            "en",
        ]
    # Reuse only verified media. Start with neither an active intake nor a new draft.
    home = editions.MANUAL / permit.sha256
    for name in assets:
        copy_file(WORK / home / name, ROOT / home / name)
    with chdir(ROOT):
        if editions.recorded(permit) != meta:
            raise ValueError("proxy mismatch")
        target = dictate.plan(meta, EN)
        if target.request != control.request.model_copy(update={"hint": "en"}):
            raise ValueError("intervention changed more than the hint")
        if not run:
            target.saved()

        def invoke(*flags: str) -> Path:
            start = perf_counter()
            call = subprocess.run(
                [*args, *flags],
                stdin=subprocess.DEVNULL,
                text=True,
                capture_output=True,
                timeout=120,
                check=False,
            )
            record = re.search(
                r"^Private library (data/jobs/books/library-[a-f0-9]{64}\.html)$", call.stdout, re.M
            )
            if call.returncode or record is None:
                raise RuntimeError(f"import failed ({call.returncode})")
            print(
                "Import",
                "cached-only" if flags else "fresh" if "Fresh slot" in call.stdout else "reused",
                f"{perf_counter() - start:.3f} s",
                "peak child KiB",
                resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                flush=True,
            )
            return Path(record[1])

        file = invoke() if run else invoke("--cached-only")
        row = target.saved()
        if ingest.request()[1] != permit or target.saved() != row:
            raise ValueError("misbound request")
        print("Digest", row.checksum, "audio", meta.audio, "config", row.request.config)
        a = evaluate(s, permit, control)
        b = evaluate(s, permit, row)
        print(
            "Same text",
            tuple(q.text for q in a.segments) == tuple(q.text for q in b.segments),
            "same word clocks",
            tuple(q.words for q in a.segments) == tuple(q.words for q in b.segments),
        )
        if not run:
            if invoke("--cached-only") != file or target.saved() != row:
                raise ValueError("receipt or HTML changed")
            print("Repeat HTML", digest(file))
            subprocess.run(["node", "scripts/draft-check.mjs", str(file)], timeout=55, check=True)


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] not in (["run"], ["check"]):
        raise SystemExit("expected run or check")
    exercise(run=sys.argv[1] == "run")
