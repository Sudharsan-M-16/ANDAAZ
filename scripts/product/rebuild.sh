#!/usr/bin/env bash
# Two independent checkouts of HEAD. No model caches, submission kit or owner data.
set -euo pipefail
umask 077
root=$(git rev-parse --show-toplevel)
revision=$(git rev-parse --verify HEAD)
scratch=${1:?use make clean-product-check}
test -d "$scratch" && test ! -L "$scratch" && test -z "$(ls -A -- "$scratch")" || exit 2
export UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never UV_CACHE_DIR=/tmp/andaaz-uv
export npm_config_offline=true npm_config_ignore_scripts=true
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OTEL_SDK_DISABLED=true AWS_EC2_METADATA_DISABLED=true
export NO_COLOR=1 TMPDIR="$scratch"
export GIT_TERMINAL_PROMPT=0 GIT_ALLOW_PROTOCOL=file
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=$(git show -s --format=%ct "$revision")
unset PYTHONPATH VIRTUAL_ENV FORCE_COLOR UV_PROJECT_ENVIRONMENT
# This is a new checkout. Inherited recursive Make flags can add directory
# banners to data-only commands and redirect task variables into the clone.
unset MAKEFLAGS MFLAGS MAKELEVEL MAKEOVERRIDES
stage() {
    local log="$scratch/stage.log"
    printf 'Running %s\n' "$*"
    if ! "$@" >"$log" 2>&1; then
        tail -30 "$log" >&2
        return 1
    fi
    grep -E '([0-9]+ passed|OFFLINE VERIFICATION PASSED|Tests +[0-9]+ passed|Two isolated runs|Generated timeline|covered_branches)' "$log" || true
}
printf 'Locked product revision %s\n' "$revision"
for copy in first second; do
    home="$scratch/$copy"
    printf 'Checkout %s\n' "$copy"
    git clone --quiet --no-local --single-branch --no-tags -- "$root" "$home"
    (
        cd "$home"
        test "$(git rev-parse HEAD)" = "$revision"
        test -z "$(git status --porcelain)"
        for item in data/raw data/jobs data/processed artifacts models frontend/public/lesson frontend/public/held-out; do
            test ! -e "$item" && test ! -L "$item" || exit 1
        done
        stage make setup
        if [[ "$copy" == first ]]; then
            stage make verify
            stage make proxy-check selection-check
        else
            stage make build
            stage make coverage branch-floor
        fi
        stage uv build --offline
        .venv/bin/python -m scripts.product.rebuild > "$scratch/$copy.json"
        test "$(git rev-parse HEAD)" = "$revision"
        test -z "$(git status --porcelain)"
    )
done
diff -u "$scratch/first.json" "$scratch/second.json"
cat "$scratch/first.json"
printf 'Both checkout builds matched byte for byte. Both Git states clean. No model request.\n'
