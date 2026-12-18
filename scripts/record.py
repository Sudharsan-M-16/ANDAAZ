"""Run an explicit local command and retain its real output and hash-chained receipt."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    command = sys.argv[1:]
    if not command:
        raise SystemExit("Usage: python scripts/record.py COMMAND [ARG ...]")
    result = subprocess.run(command, cwd=ROOT, capture_output=True, check=False)
    output = result.stdout + result.stderr
    digest = hashlib.sha256(output).hexdigest()
    evidence = ROOT / "evidence" / f"{digest}.txt"
    evidence.write_bytes(output)
    ledger = ROOT / "docs/execution-ledger.jsonl"
    previous = ledger.read_bytes().splitlines()[-1] if ledger.exists() else b""
    entry = {
        "at": datetime.now(UTC).isoformat(),
        "command": command,
        "exit_code": result.returncode,
        "output_sha256": digest,
        "evidence": str(evidence.relative_to(ROOT)),
        "previous_sha256": hashlib.sha256(previous).hexdigest(),
    }
    # Sequential invocation only; never rewrites previous entries.
    with ledger.open("a") as stream:
        stream.write(json.dumps(entry, sort_keys=True) + "\n")
    sys.stdout.buffer.write(output)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
