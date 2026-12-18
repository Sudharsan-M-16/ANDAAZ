import json
import sys

sys.stdin.read()

print(
    json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": (
                    "Read docs/checkpoint.md and docs/tasks.json "
                    "before resuming implementation. "
                    "Follow AGENTS.md and RTK.md. "
                    "Verify actual repository state against recorded evidence."
                ),
            }
        }
    )
)
