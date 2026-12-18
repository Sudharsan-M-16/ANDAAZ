"""Inactive hook candidate: no tools, network, raw event logs, or repair loops."""

import json
import sys
from pathlib import Path

# Consume but never retain tool arguments or conversation contents.
sys.stdin.read()
root = Path(__file__).resolve().parents[1]
event = sys.argv[1]
if event == "SessionStart":
    message = "Read docs/checkpoint.md and docs/tasks.json; preserve AGENTS.md and RTK.md."
elif event == "PreCompact":
    message = "Update docs/checkpoint.md with completed work, blockers and next command before compaction."
elif event == "PostToolUse":
    marker = root / ".harness/verification-stale"
    marker.parent.mkdir(exist_ok=True)
    marker.touch()
    message = ""
elif event == "Stop":
    message = "Report actual evidence and unresolved blockers. Run make verify once after changes; never start an automatic repair loop."
else:
    raise ValueError(event)
print(json.dumps({"systemMessage": message} if message else {}))
