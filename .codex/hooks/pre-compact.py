import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.stdin.read()
root = Path(__file__).resolve().parents[2]


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True, timeout=5).strip()


state = {
    "timestamp": datetime.now(UTC).isoformat(),
    "commit": git("rev-parse", "HEAD"),
    "dirty": bool(git("status", "--porcelain")),
    "documents": {},
}

for name in ("docs/checkpoint.md", "docs/tasks.json"):
    path = root / name
    state["documents"][name] = (
        hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    )

output = root / ".harness/precompact.json"
output.parent.mkdir(exist_ok=True)
output.write_text(json.dumps(state, indent=2) + "\n")

print("{}")
