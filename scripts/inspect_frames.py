"""Preview or explicitly start private local image selection. No cloud or unattended starts."""

import argparse
import asyncio
import logging
import os
import subprocess
import sys
import zipfile
from collections.abc import Iterable
from pathlib import Path
from time import perf_counter_ns

from scripts import frames, local_choice, statements

from andaaz.allowance import Allowance, BudgetError
from andaaz.dictation import Choice
from andaaz.frame_grid import selected
from andaaz.inspection import Scope
from andaaz.privacy import owner_command
from andaaz.selection_store import HOME, History, Snapshot
from andaaz.subprocesses import bounded

ROOT = Path(__file__).resolve().parents[1]


def _total(values: Iterable[int | None]) -> str:
    total = 0
    for n in values:
        if n is None:
            return "unknown"
        total += n
    return str(total)


def show(snapshot: Snapshot) -> int:
    if snapshot.documents:
        result = snapshot.documents.result
        print(
            f"Private revision {snapshot.revision} · {len(result.trace.calls)} original attempts · "
            f"{sum(c.selected_frame_id is not None for c in result.recipe.cue_cards)} proposed images · "
            f"{result.stats.abstentions} declined · {result.stats.validation_failures} invalid."
        )
        stages = result.trace.stage_times_ms
        print("Original stages in ms · " + " · ".join(f"{k} {v}" for k, v in stages.items()))
        calls = result.trace.calls
        print(
            f"{sum(c.latency_ms for c in calls)} ms across attempts · "
            f"{_total(c.input_tokens for c in calls)} input tokens · "
            f"{_total(c.output_tokens for c in calls)} output tokens · no cloud charges."
        )
        print("Experimental model choices need human review. No sharing or public export.")
        return 0
    print(f"Revision {snapshot.revision} · {snapshot.status}. No usable selection result.")
    return 5


def run(mode: str, choice: Choice | None, extend: bool, start: bool, rerun: bool) -> int:
    tick = perf_counter_ns()
    source, book = statements.selected_book(mode, choice)
    upstream = source.upstream(mode)
    intake_ms = (perf_counter_ns() - tick) // 1_000_000

    def current() -> statements.Input:
        return statements.load(mode, choice)

    tick = perf_counter_ns()
    bundle, fresh = frames.collect(source, book.video, current, extend=extend)
    frames_ms = (perf_counter_ns() - tick) // 1_000_000
    scope = Scope(source.permit, source.speech, bundle, local_choice.route())
    history = History(HOME / source.permit.sha256, Allowance(), scope)
    before = history.inspect()
    print(upstream)
    action = "generated" if fresh else "rechecked"
    print(f"This session · source check {intake_ms} ms · frames {action} {frames_ms} ms")
    eligible = sum(selected(c)[0] == "READY" for c in bundle.evidence.cues)
    print(f"Private preview · {eligible} eligible cues · at most {2 * eligible} local requests.")
    if before.run is not None and (not rerun or before.status in ("ACTIVE", "UNKNOWN", "PAUSED")):
        print("Reopened without inference. New calls on reopen · 0")
        return show(before)
    if not (start or rerun):
        print("No selection yet. Use START=1 to request a new local run.")
        return 0
    if not sys.stdin.isatty() or (rerun and before.run is None):
        print(
            "Start requires a terminal. Rerun requires a prior settled revision.", file=sys.stderr
        )
        return 3
    print(
        f"One local run with {scope.route.model}. Sends eligible quotes and JPEGs to local "
        "Ollama. Check local permission and disable request logging before continuing."
    )
    challenge = f"RERUN {before.revision}" if rerun else "START"
    if input(f"Type {challenge} to proceed or press Enter to stop. ") != challenge:
        print("No run confirmed.", file=sys.stderr)
        return 3
    raw, _ = bounded(["git", "-C", str(ROOT), "rev-parse", "HEAD"], timeout=5, output_limit=65)
    revision = raw.decode("ascii").strip()
    snapshot = asyncio.run(
        history.execute(
            before,
            revision,
            local_choice.dispatch,
            lambda: current() == source,
            rerun=rerun,
            preflight_ms=(intake_ms, frames_ms),
        )
    )
    return show(snapshot)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--start", action="store_true")
    group.add_argument("--rerun", action="store_true")
    parser.add_argument("--extend", action="store_true")
    parser.add_argument("mode", choices=("manual", "edition", "draft"))
    parser.add_argument("variant", nargs="?", choices=("small", "large-v3", "indic"))
    parser.add_argument("hint", nargs="?", choices=("en", "ta", "hi", "auto"))
    args = parser.parse_args()
    try:
        choice = Choice(variant=args.variant, hint=args.hint) if args.variant or args.hint else None
        return run(args.mode, choice, args.extend, args.start, args.rerun)
    except BudgetError:
        print("Run blocked. Check permission, revision and local-budget.", file=sys.stderr)
        return 4
    except (KeyboardInterrupt, EOFError):
        print("Stopped. Check local-budget for unresolved work.", file=sys.stderr)
        return 5
    except (
        OSError,
        ValueError,
        RuntimeError,
        KeyError,
        subprocess.SubprocessError,
        zipfile.BadZipFile,
    ):
        print(
            "Private selection unavailable. Check intake, original evidence and permission.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    os.environ["OTEL_SDK_DISABLED"] = "true"
    raise SystemExit(owner_command(main, exclusive=True))
