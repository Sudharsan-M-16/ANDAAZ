# ANDAAZ engineering harness

Baseline: 403b81a. Python 3.12/uv, strict Pyright, Ruff and Pytest are retained. React/Vite is a minimal readiness shell with strict TypeScript, ESLint, Vitest and a Playwright browser smoke test. No generation features or cloud integration exist yet.

`make doctor` reports local prerequisites. `make setup` downloads locked dependencies and needs network approval in the agent sandbox. Dependency resolution is currently blocked by DNS: uv.lock remains the baseline lock and frontend/package-lock.json could not be generated. Do not use unlocked installs as verification evidence. After approved network access works, run `UV_CACHE_DIR=/tmp/andaaz-uv uv lock`, `make sync`, then `npm install --prefix frontend --package-lock-only --ignore-scripts --cache /tmp/andaaz-npm` and `npm ci --prefix frontend --cache /tmp/andaaz-npm`. Review both lock diffs.

`make verify` (also `make check`) runs lint, format check, strict type checking, unit/integration tests, architecture enforcement, offline secret patterns and frontend build. It never calls AWS, external APIs or AI inference. `make coverage` enforces 90% backend coverage. `make smoke` requires Playwright Chromium installed with a separately approved `cd frontend && npx --no-install playwright install chromium`. CI additionally installs OS browser dependencies. Frontend requires Node >=20.19 or >=22.12.

`make security` is a local pattern scan of tracked and nonignored candidate files, including uncommitted changes. It is not exhaustive: unsupported secret formats and ignored files require separate review. It prints paths only. `make security-audit` explicitly contacts vulnerability services through pip-audit and npm audit. It audits the installed Python environment and locked npm tree; run setup first. Network failures fail the target. Neither offline verification nor an absent audit means dependencies are safe.

`make eval` and `make release` fail with unmet prerequisites until real acceptance datasets, licensed input provenance and inference evidence exist. They cannot produce a synthetic success. No model, AWS account or paid service is provisioned or invoked.

Use `python scripts/record.py <command> ...` with the local venv Python to retain real output in content-addressed `evidence/` and append a hash-linked receipt to `docs/execution-ledger.jsonl`. Run recorder sequentially. Never record credentials. This provides tamper evidence, not signed attestation or immutable storage. Architecture success is cached by source paths/content and checker content under ignored `.harness/cache/`; other gates and audits are not cached.

See docs/checkpoint.md, docs/tasks.json, docs/decisions/0001-harness.md and docs/hooks-review.md. Existing instructions and skills are preserved. Hooks are proposed only. No commits, push, hosted CI or deployment were performed.
