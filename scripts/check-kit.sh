#!/usr/bin/env bash
# Only called on a newly extracted, byte-verified kit. Use the same warm caches as clean-check.
set -euo pipefail
export UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never npm_config_offline=true npm_config_ignore_scripts=true
export NO_COLOR=1 HF_HUB_OFFLINE=1 OTEL_SDK_DISABLED=true AWS_EC2_METADATA_DISABLED=true
unset VIRTUAL_ENV FORCE_COLOR
cd "$1"
sha256sum --strict --check --quiet SHA256SUMS
test -z "$(find . -type l -print -quit)"
test ! -e ANDAAZ/.git
test ! -e ANDAAZ/data/jobs
test ! -e ANDAAZ/evals/annotations
test ! -e ANDAAZ/frontend/public/lesson
printf 'All file checksums verified. Source kit contains no private jobs, Git history or annotations.\n'
mkdir -p ANDAAZ/artifacts/submission ANDAAZ/frontend/public
cp -- ANDAAZ.mp4 thumbnail.jpg ANDAAZ.en.srt ANDAAZ/artifacts/submission/
cp -R -- player/frontend/dist/{lesson,held-out} ANDAAZ/frontend/public/
cd ANDAAZ
make setup >../install.log 2>&1 || { tail -20 ../install.log; exit 1; }
printf 'Locked dependencies installed offline.\n'
make verify >../verify.log 2>&1 || { tail -32 ../verify.log; exit 1; }
grep -E '([0-9]+ passed|OFFLINE VERIFICATION|All five judging criteria|Filmed Strands command)' ../verify.log
diff -qr --no-dereference -- frontend/dist ../player/frontend/dist
printf 'All 50 unpacked player files match the build from extracted source.\n'
make film-captures
node scripts/kit-smoke.mjs ..
