.RECIPEPREFIX := >
.DEFAULT_GOAL := check
BIN := .venv/bin
PY := $(BIN)/python
.PHONY: sync setup doctor lint format format-check typecheck test coverage architecture security security-audit verify check eval release frontend-ready build smoke
sync:
> UV_CACHE_DIR=/tmp/andaaz-uv uv sync --locked
setup: sync
> cd frontend && npm ci --ignore-scripts --no-fund --no-audit --cache /tmp/andaaz-npm
doctor:
> $(PY) scripts/harness.py doctor
frontend-ready:
> @test -f frontend/package-lock.json -a -d frontend/node_modules || { echo "BLOCKED: frontend lockfile and local dependencies required; see README.md"; exit 2; }
lint: frontend-ready
> $(BIN)/ruff check .
> cd frontend && npm run lint
format:
> $(BIN)/ruff check --fix .
> $(BIN)/ruff format .
format-check:
> $(BIN)/ruff format --check .
typecheck: frontend-ready
> $(BIN)/pyright
> cd frontend && npm run typecheck
test: frontend-ready
> $(BIN)/pytest -q
> cd frontend && npm test
coverage:
> $(BIN)/pytest -q --cov=andaaz --cov-report=term-missing --cov-fail-under=90
architecture:
> $(PY) scripts/harness.py architecture
security:
> $(PY) scripts/harness.py security
# Explicit network operations: skipped/unavailable audits are failures, never passes.
security-audit:
> $(BIN)/pip-audit --local
> cd frontend && npm audit --audit-level=low
build: frontend-ready
> cd frontend && npm run build
smoke: frontend-ready
> cd frontend && npm run smoke
verify: lint format-check typecheck test architecture security aws-check study-check build
> @echo "OFFLINE VERIFICATION PASSED; network audits and browser smoke are separate"
check: verify
.PHONY: submission-check
verify: submission-check
submission-check:
> $(PY) scripts/submission.py
eval:
> $(PY) scripts/harness.py eval
release: aws-check study-check film-receipts submission-check
> $(PY) scripts/harness.py release

# Explicit product workflows. Offline verification never runs models or fetches recordings.
.PHONY: source acquire process replay view
source acquire:
> $(BIN)/andaaz $@
process:
> HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OTEL_SDK_DISABLED=true AWS_EC2_METADATA_DISABLED=true timeout 30m $(BIN)/andaaz process
replay:
> $(BIN)/andaaz replay
view: frontend-ready
> cd frontend && npm run dev -- --port 5173 --strictPort
.PHONY: view-windows edge-check screenshots
view-windows: build
> node.exe "$$(wslpath -w "$$PWD/play.mjs")"
edge-check: build
> mkdir -p artifacts/review
> timeout 45s node.exe "$$(wslpath -w "$$PWD/scripts/edge-check.mjs")"
screenshots: build
> node scripts/review.mjs
.PHONY: vision-check aws-check
vision-check:
> OTEL_SDK_DISABLED=true AWS_EC2_METADATA_DISABLED=true timeout 180s $(PY) scripts/vision_check.py
aws-check:
> $(PY) scripts/vision_check.py --offline
.PHONY: worksheet
worksheet:
> $(PY) scripts/worksheet.py
.PHONY: freeze-holdout run-holdout score study-check replay-eval sources archive
freeze-holdout:
> $(PY) scripts/benchmark.py freeze
run-holdout:
> HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OTEL_SDK_DISABLED=true AWS_EC2_METADATA_DISABLED=true timeout 30m $(PY) scripts/benchmark.py run
score:
> $(PY) scripts/benchmark.py score
study-check:
> $(PY) scripts/benchmark.py check
sources: source
> $(PY) scripts/benchmark.py source
replay-eval:
> $(PY) scripts/benchmark.py replay
archive: aws-check replay replay-eval
.PHONY: review review-edit review-jollof review-edit-jollof review-private review-edit-private
review review-edit review-jollof review-edit-jollof review-private review-edit-private:
> $(PY) scripts/owner.py $(if $(findstring jollof,$@),--lesson jollof) $(if $(findstring private,$@),--lesson private) $(if $(findstring edit,$@),--edit)
.PHONY: local-check local-process local-viewer
local-check:
> $(PY) scripts/ingest.py check
local-process:
> HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OTEL_SDK_DISABLED=true AWS_EC2_METADATA_DISABLED=true NO_PROXY=localhost,127.0.0.1 timeout 30m $(PY) scripts/ingest.py process
local-viewer: frontend-ready
> $(PY) scripts/ingest.py viewer
.PHONY: local-smoke
local-smoke: frontend-ready
> $(PY) scripts/ingest.py smoke
.PHONY: candidate assets-check
assets-check:
> $(PY) scripts/candidate.py
candidate: verify coverage smoke assets-check
.PHONY: clean-check
clean-check:
> bash scripts/clean-check.sh
.PHONY: freeze-check
freeze-check: aws-check study-check assets-check
> $(PY) scripts/freeze_candidate.py

# These checks never run models. Only the explicit vision-check target does new inference.
.PHONY: film-receipts film-check film-captures film-playback film-render
verify: film-receipts
film-receipts:
> $(PY) scripts/check_film.py --receipts
film-check: freeze-check
> $(PY) scripts/check_film.py
film-captures: freeze-check
> $(PY) scripts/check_film.py --with-captures
film-playback:
> timeout 55s node.exe "$$(wslpath -w "$$PWD/scripts/film/playback.mjs")"
film-render: freeze-check
> node scripts/film/art.mjs --extract
> node scripts/film/render.mjs
> $(PY) scripts/check_film.py --with-captures

# Local handoff only. The candidate and verified footage are both mandatory.
.PHONY: kit kit-check kit-movie
kit: candidate film-captures
> $(PY) scripts/build_kit.py
kit-check:
> $(PY) scripts/build_kit.py --check
kit-movie:
> timeout 80s node.exe "$$(wslpath -w "$$PWD/scripts/kit-smoke.mjs")" "$$(wslpath -w "$$PWD/artifacts/submission/ANDAAZ-Winter-Hacks-$$(git rev-parse --verify HEAD | cut -c1-12)")" --movie
