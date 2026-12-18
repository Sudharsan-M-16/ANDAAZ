#!/usr/bin/env bash
set -euo pipefail

cat >/dev/null

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if OUTPUT=$(timeout 15s codex sandbox \
    --profile andaaz \
    --permission-profile andaaz-hardened \
    --cd "$ROOT" -- \
    .venv/bin/ruff check --no-cache src tests scripts 2>&1)
then
    printf '{}\n'
else
    printf '%s\n' "$OUTPUT" | tail -15 | jq -Rs \
        '{systemMessage: ("Post-edit lint check failed:\n" + .)}'
fi
