"""Check every ledger entry without printing commands, paths or output."""

import hashlib
import json
import stat
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field
from record import ROOT, private_command, withheld

# Last legacy receipt matching the original private-path test. Pin the entire
# preceding chain. Later entries with identical output must still pass today.
HISTORY = 165
PIN = "014bf8981cb5eaa3dd4cc90d90a8b87fbfcbc01f8d613a8376c167f7f34065f4"


class Entry(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    command: list[str] = Field(min_length=1)
    at: str
    exit_code: int
    output_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    previous_sha256: str
    evidence: str


def contents(path: Path) -> bytes:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("expected regular file")
    return path.read_bytes()


def audit(root: Path) -> tuple[int, int, int]:
    folder = root / "evidence"
    if folder.is_symlink() or (root / "docs").is_symlink():
        raise ValueError("linked directory")
    ledger = contents(root / "docs/execution-ledger.jsonl")
    rows = ledger.splitlines()
    if len(rows) < HISTORY or not ledger.endswith(b"\n"):
        raise ValueError("truncated history")
    previous = b""
    seen: set[str] = set()
    legacy = 0
    for i, raw in enumerate(rows, 1):
        item = Entry.model_validate_json(raw)
        stamp = datetime.fromisoformat(item.at)
        if (
            json.dumps(item.model_dump(), sort_keys=True).encode() != raw
            or stamp.tzinfo != UTC
            or stamp.isoformat() != item.at
            or item.previous_sha256 != hashlib.sha256(previous).hexdigest()
            or item.evidence != f"evidence/{item.output_sha256}.txt"
            or (i == HISTORY and hashlib.sha256(raw).hexdigest() != PIN)
        ):
            raise ValueError("ledger identity")
        output = contents(root / item.evidence)
        if hashlib.sha256(output).hexdigest() != item.output_sha256:
            raise ValueError("output identity")
        if private_command(item.command) or withheld(output.decode()):
            if i > HISTORY:
                raise ValueError("private content")
            legacy += 1
        previous = raw
        seen.add(item.evidence)
    if seen != {p.relative_to(root).as_posix() for p in folder.iterdir()}:
        raise ValueError("unregistered evidence")
    return len(rows), len(seen), legacy


def main(root: Path = ROOT) -> int:
    try:
        rows, files, legacy = audit(root)
    except (OSError, ValueError, OverflowError):
        print("Receipt check failed. Inspect the private local copy for integrity and disclosure.")
        return 1
    print(
        f"{rows} linked entries · {files} distinct outputs · {legacy} historical pattern matches in first {HISTORY} entries · zero matches in {rows - HISTORY} subsequent entries."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
