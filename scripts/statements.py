"""Save or verify an immutable private v1 transcript and its source-grounded cues."""

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from scripts import dictate, editions, ingest
from scripts.library import Book

from andaaz.cache import fingerprint
from andaaz.dictation import Choice, Receipt, Response
from andaaz.library import Chapter
from andaaz.local import Permit, check_partition
from andaaz.privacy import JOBS, owner_command, private_directory
from andaaz.retirement import names
from andaaz.session import checked_file, lock_job, save_new
from andaaz.statements import VERSION, derive, transcribed, verify
from andaaz.v1 import LIMIT, Candidates, Transcript, parse

HOME = JOBS / "statements"
FILES = r"(?:\.lock|j[a-f0-9]{32}-[a-f0-9]{32}\.(?:transcript|candidates)\.json)"


@dataclass(frozen=True)
class Input:
    permit: Permit
    revision: str
    speech: Transcript

    @property
    def job(self) -> str:
        return (
            "j"
            + fingerprint(
                VERSION, self.permit.model_dump(), self.revision, self.speech.model_dump()
            )[:32]
        )

    @property
    def automated(self) -> bool:
        # No automatic draft can issue measurements, even above both thresholds.
        return self.speech.source == "ASR"

    def upstream(self, mode: str) -> str:
        if mode == "edition":
            # The English job prints its original measurements during verified_job().
            return "Based on the verified English recording and current edition."
        meta = editions.recorded(self.permit)
        if meta.video != self.speech.proxy_sha256 or meta.end_ms != self.speech.duration_ms:
            raise ValueError("mismatched preparation receipt")
        media = "unknown" if meta.preparation_ms is None else f"{meta.preparation_ms} ms"
        speech = f"ASR {self.speech.runtime_ms} ms" if self.automated else "human transcript"
        return f"Original media {media} · {speech}"


def bind(permit: Permit, book: Chapter, row: Receipt | None = None) -> Input:
    origin = book.origin
    if (origin.source, origin.title, origin.credit, origin.offset_ms) != (
        permit.sha256,
        permit.dish,
        permit.credit,
        0,
    ):
        raise ValueError("wrong recording")
    revision = origin.revision
    if origin.kind == "ASR":
        run = ingest.SpeechRun.model_validate_json(
            checked_file(ingest.JOBS / permit.sha256 / "asr-run.json", 16384)
        )
        if (run.proxy_sha256, run.provenance.model, run.provenance.revision) != (
            origin.proxy,
            origin.engine,
            origin.revision,
        ):
            raise ValueError("unbound ASR record")
        speech = transcribed(book, english_ms=run.runtime_ms)
        revision = fingerprint(run.model_dump())
    elif origin.kind == "DRAFT":
        if row is None or not isinstance(row.result, Response):
            raise ValueError("missing draft")
        original = row.chapter(permit)
        if original.origin != origin or original.quotes != book.quotes:
            raise ValueError("wrong draft")
        revision = row.checksum
        speech = transcribed(book, row)
    else:
        speech = transcribed(book)
    return Input(permit, revision, speech)


def load(mode: str, choice: Choice | None = None) -> Input:
    return context(mode, choice)[0]


def context(mode: str, choice: Choice | None = None) -> tuple[Input, Path]:
    source, book = selected_book(mode, choice)
    return source, book.video


def selected_book(mode: str, choice: Choice | None = None) -> tuple[Input, Book]:
    _, permit = ingest.request()
    if (mode == "draft") != (choice is not None) or mode not in ("draft", "manual", "edition"):
        raise ValueError("unknown source")
    book = editions.project(permit, manual=mode == "manual", draft=choice).book()
    row = dictate.plan(editions.recorded(permit), choice).saved() if choice else None
    return bind(permit, book.chapter, row), book


def save(source: Input, recheck: Callable[[], Input]) -> tuple[Candidates, bool]:
    """One immutable pair per input. Re-read a matching pair, never repair it in place."""
    check_partition(source.permit.sha256)
    check_partition(source.speech.proxy_sha256)
    home = HOME / source.permit.sha256
    with private_directory(home, create=True) as parent, lock_job(home):
        if os.fstat(parent).st_mode & 0o077:
            raise ValueError("private directory required")
        paths = names(home)
        if any(not re.fullmatch(FILES, p) for p in paths):
            raise ValueError("foreign statement files")
        job = source.job
        found = {name for name in paths if name.startswith(job + "-")}
        fresh = not found
        if fresh and len(paths) > 509:
            raise ValueError("statement inventory full")
        run = uuid4() if fresh else UUID(hex=min(found).split("-")[1].split(".")[0])
        stem = f"{job}-{run.hex}."
        transcript = stem + "transcript.json"
        candidates = stem + "candidates.json"
        if fresh:
            cues = derive(source.speech, job, run, draft=source.automated)
            t = source.speech.model_dump_json().encode()
            c = cues.model_dump_json().encode()
            if parse("transcript", t) != source.speech or parse("candidates", c) != cues:
                raise ValueError("invalid export")
            if recheck() != source:
                raise ValueError("source revision changed")
            save_new(home, transcript, t)
            save_new(home, candidates, c)
        elif found != {transcript, candidates}:
            raise ValueError("incomplete or ambiguous run")
        saved = checked_file(home / transcript, LIMIT)
        candidate_bytes = checked_file(home / candidates, LIMIT)
        evidence = parse("candidates", candidate_bytes)
        if (
            saved != source.speech.model_dump_json().encode()
            or not isinstance(evidence, Candidates)
            or evidence.model_dump_json().encode() != candidate_bytes
        ):
            raise ValueError("changed statement files")
        verify(source.speech, evidence, job, run, draft=source.automated)
        if recheck() != source:
            raise ValueError("source revision changed")
        return evidence, fresh


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("manual", "edition", "draft"))
    parser.add_argument("variant", nargs="?", choices=("small", "large-v3", "indic"))
    parser.add_argument("hint", nargs="?", choices=("en", "ta", "hi", "auto"))
    args = parser.parse_args()
    try:
        choice = Choice(variant=args.variant, hint=args.hint) if args.variant or args.hint else None

        def current() -> Input:
            return load(args.mode, choice)

        source = current()
        cues, fresh = save(source, current)
        print(
            "Private statements",
            "saved" if fresh else "verified",
            "· ASR, measurements withheld" if source.automated else "· human transcript",
            "· cues",
            len(cues.cues),
            "· omitted",
            cues.truncated_cues,
            "· amounts",
            sum(len(c.explicit_amounts) for c in cues.cues),
        )
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, RecursionError):
        print(
            "Statements unavailable. Check permission, timed transcript, saved speech and file integrity.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(owner_command(main, exclusive=True))
