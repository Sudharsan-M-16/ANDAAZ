.RECIPEPREFIX := >
.DEFAULT_GOAL := check

BIN := .venv/bin

.PHONY: sync lint format format-check typecheck test coverage check

sync:
> uv sync --locked

lint:
> $(BIN)/ruff check .

format:
> $(BIN)/ruff check --fix .
> $(BIN)/ruff format .

format-check:
> $(BIN)/ruff format --check .

typecheck:
> $(BIN)/pyright

test:
> $(BIN)/pytest -q

coverage:
> $(BIN)/pytest -q --cov=andaaz --cov-report=term-missing

check: lint format-check typecheck test
> @echo "ALL QUALITY GATES PASSED"
