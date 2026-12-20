"""Make or reproduce a private, source-bound ZIP of candidate images without inference."""

import argparse
import os
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from time import perf_counter_ns
from uuid import UUID, uuid4

from scripts import cards, library, statements

from andaaz.card_review import review
from andaaz.dictation import Choice
from andaaz.frame_bundle import MAX_PACK, Bundle, build, job_for
from andaaz.frame_grid import selected
from andaaz.local import check_partition
from andaaz.privacy import JOBS, owner_command, private_directory
from andaaz.retirement import names
from andaaz.session import checked_bytes, lock_job, save_new
from andaaz.v1 import Candidates

HOME = JOBS / "frames"
FILES = r"(?:\.lock|j[0-9a-f]{32}-[0-9a-f]{32}\.zip)"


def save(
    source: statements.Input,
    video: Path,
    recheck: Callable[[], statements.Input],
    *,
    extend: bool = False,
) -> tuple[Candidates, bool]:
    bundle, fresh = collect(source, video, recheck, extend=extend)
    return bundle.evidence, fresh


def collect(
    source: statements.Input,
    video: Path,
    recheck: Callable[[], statements.Input],
    *,
    extend: bool = False,
) -> tuple[Bundle, bool]:
    speech, _ = statements.save(source, recheck)
    home = HOME / source.permit.sha256
    with private_directory(home, create=True) as parent, lock_job(home):
        paths = names(home)
        if os.fstat(parent).st_mode & 0o077 or any(not re.fullmatch(FILES, p) for p in paths):
            raise ValueError("expected private frame inventory")
        job = job_for(speech, extend)
        found = [p for p in paths if p.startswith(job + "-")]
        fresh = not found
        if len(found) > 1 or (fresh and len(paths) >= 512):
            raise ValueError("ambiguous or full frame inventory")
        run = uuid4() if fresh else UUID(hex=found[0].split("-")[1][:-4])
        filename = f"{job}-{run.hex}.zip"
        bundle = build(video, source.speech, speech, source.job, run, extend=extend)
        if bundle.evidence.job_id != job or recheck() != source:
            raise ValueError("source changed during extraction")
        if fresh:
            used = sum(os.stat(p, dir_fd=parent, follow_symlinks=False).st_size for p in paths)
            if used + len(bundle.content) > 350_000_000:
                raise ValueError("local frame inventory full")
            save_new(home, filename, bundle.content)
        # Never extract a user-supplied ZIP. Recompute every member and compare the entire file.
        if checked_bytes(home / filename, MAX_PACK) != bundle.content:
            raise ValueError("frame evidence mismatch")
        check_partition(source.permit.sha256)
        check_partition(source.speech.proxy_sha256)
        return bundle, fresh


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cards",
        action="store_true",
        help="Check private transcript cards alongside the JPEG pairs.",
    )
    parser.add_argument(
        "--read-cards",
        action="store_true",
        help="Save a private offline review of verified speech and possible views.",
    )
    parser.add_argument("mode", choices=("manual", "edition", "draft"))
    parser.add_argument("variant", nargs="?", choices=("small", "large-v3", "indic"))
    parser.add_argument("hint", nargs="?", choices=("en", "ta", "hi", "auto"))
    parser.add_argument(
        "--extend", action="store_true", help="Try up to 15 seconds for sparse windows."
    )
    args = parser.parse_args()
    try:
        choice = Choice(variant=args.variant, hint=args.hint) if args.variant or args.hint else None
        start = perf_counter_ns()
        source, book = statements.selected_book(args.mode, choice)
        print(source.upstream(args.mode))
        intake_done = perf_counter_ns()

        def current() -> statements.Input:
            return statements.load(args.mode, choice)

        evidence, fresh = save(source, book.video, current, extend=args.extend)
        frames_done = perf_counter_ns()
        print(
            f"This session · source check {(intake_done - start) // 1_000_000} ms · frames {(frames_done - intake_done) // 1_000_000} ms"
        )
        if args.cards or args.read_cards:
            report, created = cards.save(source, evidence)
            assembled = perf_counter_ns()
            print(f"Cards and validation {(assembled - frames_done) // 1_000_000} ms")
            if args.read_cards:
                proof = review(book.chapter, source.speech, evidence, report)
                code, css = library.reader(cards=True)

                def confirm() -> None:
                    if (
                        statements.selected_book(args.mode, choice) != (source, book)
                        or cards.save(source, evidence)[0] != report
                    ):
                        raise ValueError("changed evidence or authorization")

                books = (book,)
                parts = library.render(
                    library.catalog(books), library.films(books), code, css, proof=proof
                )
                path = library.publish_local(library.OUTPUT, parts, confirm=confirm)
                print(f"Reader build and checks {(perf_counter_ns() - assembled) // 1_000_000} ms")
                print("Private review · keep offline", path)
            print(
                "Private cards",
                "saved" if created else "checked",
                "· verified",
                len(report.cue_cards),
                "· quarantined",
                len(report.rejections),
                "· no model calls",
            )
            if report.rejections:
                print(
                    "Changed claims withheld. Use the separate quarantine report.", file=sys.stderr
                )
                return 6
            return 0
        counts = Counter(selected(c)[0] for c in evidence.cues)
        print(
            "Private candidates",
            "saved" if fresh else "verified",
            "· cues",
            len(evidence.cues),
            "· paired images",
            sum(len(c.candidate_frames) for c in evidence.cues),
            "·",
            dict(sorted(counts.items())),
            "· no model calls",
        )
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, RecursionError):
        print(
            "Frame candidates unavailable. Verify permission, source revision, proxy and saved evidence.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(owner_command(main, exclusive=True))
