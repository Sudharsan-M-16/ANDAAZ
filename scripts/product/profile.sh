#!/usr/bin/env bash
# Use a separate process for each arm and sample whole-device memory.
set -euo pipefail
umask 077
p=artifacts/product
mkdir -p "$p"
case "${1:-}" in
  property-4b|property-8b|classic-8b|ordering|inventory-4b|inventory-8b|sequence|visibility|pointers|brackets|expansion|activity) arm=$1 ;;
  *) echo "Choose one predeclared development arm" >&2; exit 2 ;;
esac
out=$(mktemp "$p/$arm-gpu-XXXXXX.csv")
nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -lms 500 > "$out" &
monitor=$!
trap 'kill "$monitor" 2>/dev/null || :; wait "$monitor" 2>/dev/null || :' EXIT
if [[ "$arm" == expansion ]]; then
  timeout 30m .venv/bin/python -B -u -m scripts.product.expansion_trial run
elif [[ "$arm" == activity ]]; then
  timeout 60m .venv/bin/python -B -u -m scripts.product.activity_trial run
elif [[ "$arm" == brackets ]]; then
  # Allow the 43 serial turns their original individual timeout plus enrollment.
  timeout 60m .venv/bin/python -B -u -m scripts.product.bracket_trial run
elif [[ "$arm" == pointers ]]; then
  timeout 25m .venv/bin/python -B -u -m scripts.product.pointer_trial run
elif [[ "$arm" == visibility ]]; then
  timeout 18m .venv/bin/python -m scripts.product.visibility_trial run
elif [[ "$arm" == sequence ]]; then
  timeout 18m .venv/bin/python -m scripts.product.sequence_trial run
elif [[ "$arm" == ordering ]]; then
  timeout 8m .venv/bin/python -m scripts.product.ordering run
elif [[ "$arm" == inventory-* ]]; then
  timeout 6m .venv/bin/python -m scripts.product.inventory "run-${arm#inventory-}"
else
  timeout 30m .venv/bin/python -m scripts.product.vision run "$arm"
fi
awk 'NF && $1 ~ /^[0-9]+$/ {if(!n)start=$1; n++; if($1>max)max=$1} END{if(!n)exit 1;print "GPU samples",n,"initial MiB",start,"peak MiB",max}' "$out"
sha256sum "$out"
