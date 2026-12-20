#!/usr/bin/env bash
# Offline research replication. Use only the tracked score inputs, never the owner datasets.
set -euo pipefail
umask 077
revision=$(git rev-parse --verify HEAD)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
work="$scratch/tree"
mkdir "$work" "$scratch/home"
export PATH="$PWD/.venv/bin:/usr/bin:/bin"
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OTEL_SDK_DISABLED=true
export AWS_EC2_METADATA_DISABLED=true PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
summaries=(vision-results.json order-results.json inventory-results.json losses.json navigation-results.json)
folder=docs/evaluation/product
excluded=()
for file in "${summaries[@]}"; do
    excluded+=("--exclude=$folder/$file")
    git show "$revision:$folder/$file" | sha256sum | cut -d' ' -f1 > "$scratch/$file.sha"
done
git archive "$revision" -- Makefile src scripts/product scripts/rc2 \
    data/measure-patterns.json data/visual-observations.json "$folder" \
    docs/evaluation/rc2/{sdk-trace,camera-results,trial-inputs,trial-results}.json |
    tar -xf - -C "$work" "${excluded[@]}"
cd "$work"
export HOME="$scratch/home" PYTHONPATH="$work/src"
test ! -e artifacts && test ! -e data/raw && test ! -e data/jobs && test ! -e models
for file in "${summaries[@]}"; do test ! -e "$folder/$file"; done
python - <<'PY'
from pathlib import Path
import andaaz, scripts.product.score
for source in (andaaz.__file__, scripts.product.score.__file__):
    if not Path(source).resolve().is_relative_to(Path.cwd()):
        raise SystemExit("unexpected import outside clean snapshot")
PY
printf 'Recounting %s with locked interpreter and %d summaries absent\n' "$revision" "${#summaries[@]}"
make PY=python product-score product-order-count product-inventory-score product-losses \
    product-navigation-score product-language-score > "$scratch/count.log"
for file in "${summaries[@]}"; do
    want=$(cat "$scratch/$file.sha")
    printf '%s  %s\n' "$want" "$folder/$file" | sha256sum --check
    printf 'SHA-256 %s\n' "$want"
done
grep -E '^(ta|auto) ' "$scratch/count.log"
test ! -e artifacts && test ! -e data/jobs && test ! -e models
printf '%d byte-identical summaries. No inference or private working data required.\n' "${#summaries[@]}"
