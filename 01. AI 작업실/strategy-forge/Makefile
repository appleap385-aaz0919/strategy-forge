# StrategyForge — local dev (no Docker)
# Works on macOS/Linux. Windows users: see scripts/*.bat or use Git Bash.

PY ?= python
PNPM ?= pnpm

.PHONY: help setup setup-api setup-web dev dev-api dev-web test test-api lint verify clean

help:
	@echo "StrategyForge — make targets"
	@echo "  setup         Install all dependencies (API + Web)"
	@echo "  setup-api     Install Python deps in apps/api/.venv"
	@echo "  setup-web     Install node deps for apps/web"
	@echo "  dev-api       Run API dev server (port 8000)"
	@echo "  dev-web       Run Web dev server (port 3000)"
	@echo "  test          Run all tests"
	@echo "  test-api      Run API pytest"
	@echo "  lint          Run linters"
	@echo "  verify        lint + typecheck + test"
	@echo "  clean         Remove build artifacts"

setup: setup-api setup-web

setup-api:
	cd apps/api && $(PY) -m venv .venv
	cd apps/api && . .venv/bin/activate && pip install -U pip && pip install -e ".[dev]"

setup-web:
	$(PNPM) install

dev-api:
	cd apps/api && . .venv/bin/activate && uvicorn strategy_forge.main:app --reload --host 127.0.0.1 --port 8000

dev-web:
	$(PNPM) --filter @strategy-forge/web dev

test: test-api

test-api:
	cd apps/api && . .venv/bin/activate && pytest

lint:
	cd apps/api && . .venv/bin/activate && ruff check src tests && black --check src tests
	$(PNPM) --filter @strategy-forge/web lint

verify: lint test

migrate:
	cd apps/api && . .venv/bin/activate && alembic upgrade head

migration:
	cd apps/api && . .venv/bin/activate && alembic revision --autogenerate -m "$(m)"

clean:
	rm -rf apps/api/.venv apps/api/.pytest_cache apps/api/htmlcov apps/api/.mypy_cache apps/api/.ruff_cache
	rm -rf apps/web/.next apps/web/node_modules
	rm -rf storage
