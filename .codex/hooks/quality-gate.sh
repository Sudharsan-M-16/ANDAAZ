#!/usr/bin/env bash

set -euo pipefail

# Consume the hook event without logging conversation data.
cat >/dev/null

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

cd "$ROOT"

if OUTPUT=$(timeout 45s codex sandbox \
    --profile andaaz \
    --permission-profile andaaz-hardened \
    --cd "$ROOT" -- make check 2>&1)
then
    printf '{}\n'
else
    printf '%s\n' "$OUTPUT" | tail -20 | jq -Rs \
        '{systemMessage: ("ANDAAZ quality gate failed:\n" + .)}'
fi
