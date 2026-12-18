# Hook proposal — explicit review required, not activated

Installed CLI: codex-cli 0.178.0. `codex features list` reports hooks stable/enabled. The locally generated app-server schema contains SessionStart, PreToolUse, PostToolUse, PreCompact and Stop. This confirms event vocabulary, not live delivery semantics. No inference or Codex session was launched to validate delivery.

Review `docs/hooks.proposed.json` and `scripts/hook_proposal.py` before copying anything to `.codex/hooks.json` or granting trust. Existing active hooks and global profiles are unchanged. Do not bypass hook trust.

- SessionStart points to checkpoint and registry without injecting duplicated instructions.
- PreToolUse retains the original Bash matcher and `rtk hook codex` exactly.
- PostToolUse marks verification stale; it stores no tool arguments and runs no checks. Marker is informational, never proof of verification. All tool events conservatively invalidate it.
- PreCompact reminds the agent to update the checkpoint; it cannot safely synthesize one itself.
- Stop replaces the current automatic nested sandbox gate with one evidence reminder. It does not block, repair, infer, or recursively invoke Codex. Quality enforcement remains in Make and CI.

Commands assume the repository working directory and installed local Python. Review that assumption against actual event delivery before activation. A direct script test checks JSON output only. No proposal is represented as trusted or activated. Approval of dependency downloads does not approve hooks.
