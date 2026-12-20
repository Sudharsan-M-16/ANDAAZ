#!/usr/bin/env bash
# Offline rerun from a clean local clone using installed caches and approved originals only.
set -euo pipefail
export UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never npm_config_offline=true npm_config_ignore_scripts=true
export NO_COLOR=1 HF_HUB_OFFLINE=1 OTEL_SDK_DISABLED=true AWS_EC2_METADATA_DISABLED=true
unset VIRTUAL_ENV FORCE_COLOR
# Clone commands must run as top-level Make invocations, including data-only CLI tests.
unset MAKEFLAGS MFLAGS MAKELEVEL MAKEOVERRIDES
case "${1:-release}" in
    release|unit) ;;
    *) echo "Expected release or unit" >&2; exit 2 ;;
esac
original=$PWD
revision=$(git rev-parse --verify HEAD)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
export TMPDIR="$scratch"
printf 'Clean tracked snapshot %s\n' "$revision"
git clone --quiet --local --no-hardlinks -- "$original" "$scratch/checkout"
cd "$scratch/checkout"
test "$(git rev-parse --verify HEAD)" = "$revision"
test -z "$(git status --porcelain)"
test ! -e frontend/public/lesson
test ! -e data/jobs
test ! -e models
make setup > "$scratch/setup.log" 2>&1 || { tail -25 "$scratch/setup.log"; exit 1; }
printf 'Locked setup from offline dependency caches passed\n'
function check_step() {
    local log="$scratch/check.log"
    if ! "$@" >"$log" 2>&1; then
        tail -32 "$log"
        return 1
    fi
    grep -E '([0-9]+ passed|OFFLINE VERIFICATION|Recorded Strands proof|Verified [0-9]+ multimodal|Local candidate|Manifest digest|Total coverage|Successfully built)' "$log" || true
}
if [[ ${1:-release} == unit ]]; then
    # TM21 stops before the separate release and media checks.
    check_step make test
    test -z "$(git status --porcelain)"
    printf 'TM21 passed in a local clone. No hosted CI claim.\n'
    exit 0
fi
check_step make verify
check_step make smoke
check_step uv build --offline
mkdir -p data/raw
for source in mugu-bondibai jollof; do
    hash=$(.venv/bin/python -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "data/sources/$source.json")
    [[ $hash =~ ^[a-f0-9]{64}$ ]]
    test -f "$original/data/raw/$hash.webm" && test ! -L "$original/data/raw/$hash.webm"
    ln -- "$original/data/raw/$hash.webm" data/raw/ 2>/dev/null || cp -- "$original/data/raw/$hash.webm" data/raw/
done
check_step make sources
printf 'Originals verified. Regenerating clips and all stills with no model caches.\n'
check_step make archive
check_step make candidate
diff -qr --no-dereference -- frontend/dist "$original/frontend/dist"
test -z "$(git status --porcelain)"
printf 'PASS · 50 static files byte-identical. Clean Git status. No model or cloud calls.\n'
