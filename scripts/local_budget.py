"""Show local job counts or reconcile one stranded run after owner confirmation."""

import argparse
import sys
from datetime import datetime

from andaaz.allowance import DAILY, IST, TOTAL, Allowance, BudgetError, Entry
from andaaz.privacy import owner_command


def challenge(entry: Entry) -> str:
    return f"IDLE {entry.key[:12]} {entry.revision}"


def show(reconcile: bool) -> int:
    ledger = Allowance()
    rows = ledger.entries()
    today = datetime.now(IST).date()
    n = sum(r.day == today for r in rows)
    print(
        f"Local runs today (India) {n}/{DAILY} · total {len(rows)}/{TOTAL} · reserved attempts {sum(len(r.calls) for r in rows)}"
    )
    active = next((r for r in rows if r.status in ("ACTIVE", "UNKNOWN")), None)
    if active is None:
        print("No unresolved run.")
        return 4 if reconcile else 0
    print(f"Run status {active.status} · pending attempt {active.pending}. No automatic retry.")
    if not reconcile:
        return 0
    print(
        "Check that local processing and model work have stopped. This closes the run permanently and retains all counts. No files are removed."
    )
    try:
        expected = challenge(active)
        if (
            input(
                f"Only after confirming the worker is idle, type {expected} or press Enter to stop. "
            )
            != expected
        ):
            return 4
        ledger.cancel(active, confirmed_idle=True)
    except (EOFError, KeyboardInterrupt, BudgetError):
        print("No reconciliation confirmed.", file=sys.stderr)
        return 4
    print("Run cancelled. Prior reservations remain counted.")
    return 0


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--reconcile", action="store_true")
    reconcile = bool(cli.parse_args().reconcile)
    return owner_command(lambda: show(reconcile), exclusive=reconcile)


if __name__ == "__main__":
    raise SystemExit(main())
