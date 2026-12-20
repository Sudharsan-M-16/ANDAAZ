"""Run an explicit local command and retain only shareable output as a raw receipt."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote

from harness import secrets

ROOT = Path(__file__).resolve().parents[1]
_PRIVATE = re.compile(
    r"[/\\](?:home|users)[/\\][^/\\\s]|\bdata[/\\](?:jobs|raw|inbox)(?:[/\\]|\b)"
    r"|[/\\]pytest-of-"
    r"|authorization\s*:\s*\S|x-amz-(?:signature|credential|security-token)\s*="
    r"|[?&](?:signature|key-pair-id)="
    r"|(?<![a-z0-9])\d{4}(?:\d{8}|-\d{4}-\d{4})(?![a-z0-9])"
    r"|data:(?:audio|image|video)/|/9j/4A|iVBORw0KGgo"
    r"""|["'](?:text|transcript|original_quote|quote_text|utterance|segments|prompt|audio|transcription)["']\s*:\s*["'\[{]"""
    r"|(?:^|\s)(?:transcript|utterance|original_quote|quote_text|transcription|prompt|quoted speech|quote)\s*[:=]\s*\S",
    re.IGNORECASE,
)

# A private review can intentionally print unlabelled speech. Refuse the entry
# point itself. Separate disposable checks and development builds remain usable.
_OWNER = re.compile(
    r"(?<![\w-])(?:"
    r"(?:edition|manual)-(?:observe|status|apply|replay|withdraw|read|proxy)"
    r"|retirement-(?:preview|apply)|vault-(?:pack|verify|restore)"
    r"|demo-(?:key|rehearse|export|withdraw)|scripts[./\\]product[./\\]demo_scope(?:\.py)?"
    r"|local-(?:budget|reconcile|check|process|status|prepare|step|resume|(?:reviewed-)?viewer|library(?:-[\w-]+)?)"
    r"|(?:read-cards|statements|inspect|cards|frames|dictate|draft-read)-(?:manual|edition|(?:small|large-v3|indic)-\w+)"
    r"|review(?:-edit)?(?:-private|-jollof)?"
    r"|scripts[./\\](?:owner|editions|ingest|inspect_frames|dictate|statements|frames|retire|vault|local_budget)(?:\.py)?"
    r"|scripts[./\\]library(?:\.py)?\s+(?:current|reviewed|collection)"
    r")(?![\w-])"
)


def withheld(text: str) -> bool:
    candidates = (text, unquote(text)) if "%" in text else (text,)
    return any("\x00" in part or _PRIVATE.search(part) or secrets(part) for part in candidates)


def private_command(command: list[str]) -> bool:
    invocation = " ".join(command)
    return withheld(invocation) or bool(_OWNER.search(invocation))


def append(command: list[str], output: bytes, status: int) -> None:
    if private_command(command) or withheld(output.decode()):
        raise ValueError("private receipt")
    digest = hashlib.sha256(output).hexdigest()
    evidence = ROOT / "evidence" / f"{digest}.txt"
    ledger = ROOT / "docs/execution-ledger.jsonl"
    if evidence.parent.is_symlink() or ledger.parent.is_symlink():
        raise ValueError("linked receipt folder")
    flags = os.O_CREAT | os.O_APPEND | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(ledger, flags, 0o600), "a+b") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("unsafe ledger")
        # Execute jobs outside the lock. Bind the next hash only after acquiring it.
        fcntl.flock(stream, fcntl.LOCK_EX)
        stream.seek(0)
        history = stream.read()
        if history and not history.endswith(b"\n"):
            raise ValueError("incomplete receipt history")
        previous = history.splitlines()[-1] if history else b""
        try:
            with evidence.open("xb") as target:
                target.write(output)
        except FileExistsError:
            if (
                evidence.is_symlink()
                or not evidence.is_file()
                or evidence.stat().st_size != len(output)
                or evidence.read_bytes() != output
            ):
                raise ValueError("unsafe evidence or digest conflict") from None
        entry = dict(
            at=datetime.now(UTC).isoformat(),
            command=command,
            exit_code=status,
            output_sha256=digest,
            evidence=str(evidence.relative_to(ROOT)),
            previous_sha256=hashlib.sha256(previous).hexdigest(),
        )
        stream.write(json.dumps(entry, sort_keys=True).encode() + b"\n")


def main() -> int:
    command = sys.argv[1:]
    if not command:
        raise SystemExit("Usage: python scripts/record.py COMMAND [ARG ...]")
    if private_command(command):
        raise SystemExit("Command withheld before execution. Use only public, relative inputs.")
    result = subprocess.run(command, cwd=ROOT, capture_output=True, check=False)
    output = result.stdout + result.stderr
    try:
        append(command, output, result.returncode)
    except (OSError, ValueError):
        raise SystemExit(
            f"Command ran with exit {result.returncode}. Receipt withheld. "
            "Review output privacy and local storage before a retry."
        ) from None
    sys.stdout.buffer.write(output)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
