.RECIPEPREFIX := >
.DEFAULT_GOAL := check
BIN := .venv/bin
PY := $(BIN)/python
.PHONY: sync setup doctor lint format format-check typecheck test coverage architecture security security-audit verify check eval release frontend-ready build smoke
sync:
> UV_CACHE_DIR=/tmp/andaaz-uv uv sync --locked
setup: sync
> cd frontend && npm ci --cache /tmp/andaaz-npm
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
verify: lint format-check typecheck test architecture security build
> @echo "OFFLINE VERIFICATION PASSED; network audits and browser smoke are separate"
check: verify
eval:
> $(PY) scripts/harness.py eval
release:
> $(PY) scripts/harness.py release
