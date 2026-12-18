# Heloyu developer commands. Run `make help` for the list.
SHELL := /bin/bash
API_DIR := services/api
COMPOSE := docker compose

# A value from .env if set there, else empty. Environment variables and `make VAR=…` still take precedence.
env-file = $(shell grep -s '^$(1)=' .env | tail -n1 | cut -d= -f2-)

API_PORT ?= $(call env-file,API_PORT)
API_PORT := $(or $(API_PORT),8000)
POSTGRES_PORT := $(or $(POSTGRES_PORT),$(call env-file,POSTGRES_PORT),5432)
REDIS_PORT := $(or $(REDIS_PORT),$(call env-file,REDIS_PORT),6379)

# Isolated test environment (compose.test.yaml). Every port is configurable via the environment or .env.
TEST_POSTGRES_PORT := $(or $(TEST_POSTGRES_PORT),$(call env-file,TEST_POSTGRES_PORT),25432)
TEST_REDIS_PORT := $(or $(TEST_REDIS_PORT),$(call env-file,TEST_REDIS_PORT),26379)
TEST_API_PORT := $(or $(TEST_API_PORT),$(call env-file,TEST_API_PORT),18000)
TEST_METRO_PORT := $(or $(TEST_METRO_PORT),$(call env-file,TEST_METRO_PORT),8082)
TEST_ADMIN_PORT := $(or $(TEST_ADMIN_PORT),$(call env-file,TEST_ADMIN_PORT),3101)
TEST_ADMIN_DOWN_PORT := $(or $(TEST_ADMIN_DOWN_PORT),$(call env-file,TEST_ADMIN_DOWN_PORT),3102)
export API_PORT POSTGRES_PORT REDIS_PORT
export TEST_POSTGRES_PORT TEST_REDIS_PORT TEST_API_PORT TEST_METRO_PORT TEST_ADMIN_PORT TEST_ADMIN_DOWN_PORT

TEST_COMPOSE := $(COMPOSE) -f compose.test.yaml -p heloyu-test
WITH_TEST_ENV := scripts/with-test-env.sh
# Backend settings for the test services. Throwaway test-only credentials (see compose.test.yaml).
TEST_ENV := ENVIRONMENT=test \
	DATABASE_URL=postgresql+asyncpg://heloyu_test:heloyu-test-only@127.0.0.1:$(TEST_POSTGRES_PORT)/heloyu_test \
	REDIS_URL=redis://127.0.0.1:$(TEST_REDIS_PORT)/0 \
	CELERY_BROKER_URL=redis://127.0.0.1:$(TEST_REDIS_PORT)/1 \
	CELERY_RESULT_BACKEND=redis://127.0.0.1:$(TEST_REDIS_PORT)/2
TEST_API_URL := http://127.0.0.1:$(TEST_API_PORT)

.DEFAULT_GOAL := help
.PHONY: help setup up down restart ps logs migrate api-test api-lint api-typecheck adb-reverse mobile android admin \
	lint typecheck test check test-env-up test-env-down test-db-reset test-unit test-integration test-mobile \
	test-mobile-e2e test-admin test-e2e test-contract coverage coverage-backend openapi \
	_integration _contract _coverage-backend

help: ## Show available commands
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

setup: ## Install all dependencies and create .env from the example
	@test -f .env || cp .env.example .env
	pnpm install --frozen-lockfile
	cd $(API_DIR) && uv sync --locked

up: ## Start the local stack (Postgres, Redis, API, worker, beat, S3, Mailpit)
	$(COMPOSE) up -d --build --wait

down: ## Stop the local stack (data volumes are kept)
	$(COMPOSE) down

restart: down up ## Restart the local stack

ps: ## Show stack status
	$(COMPOSE) ps

logs: ## Follow logs (e.g. make logs s=worker)
	$(COMPOSE) logs -f $(s)

migrate: ## Apply database migrations
	$(COMPOSE) exec api alembic upgrade head

api-test: ## Run backend unit tests (no services needed)
	cd $(API_DIR) && uv run pytest tests/unit

api-lint: ## Lint and format-check the backend
	cd $(API_DIR) && uv run ruff check . && uv run ruff format --check .

api-typecheck: ## Type-check the backend
	cd $(API_DIR) && uv run mypy

# The emulator reaches Metro and the API through adb reverse tunnels on localhost.
mobile-env = EXPO_PUBLIC_API_URL=http://localhost:$(API_PORT) REACT_NATIVE_PACKAGER_HOSTNAME=localhost

adb-reverse:
	adb reverse tcp:8081 tcp:8081
	adb reverse tcp:$(API_PORT) tcp:$(API_PORT)

mobile: adb-reverse ## Start Metro for the installed development build
	$(mobile-env) pnpm --filter @heloyu/mobile start

android: adb-reverse ## Build and install the Android development build on the running emulator, then start Metro
	$(mobile-env) pnpm --filter @heloyu/mobile android

admin: ## Start the admin dashboard in development mode (port 3001)
	API_URL=http://localhost:$(API_PORT) pnpm --filter @heloyu/admin dev

lint: api-lint ## Lint everything (and check formatting)
	pnpm lint
	pnpm format:check

typecheck: api-typecheck ## Type-check everything
	pnpm typecheck

# ---------------------------------------------------------------------------------------------------------
# Testing (docs/testing.md). Test runs never touch the development stack or its data.

test-env-up: ## Start the isolated test stack (test Postgres, Redis, API) and leave it running
	KEEP_TEST_ENV=1 $(WITH_TEST_ENV) true

test-env-down: ## Stop the isolated test stack and discard its data
	$(TEST_COMPOSE) down -v --remove-orphans

test-db-reset: ## Reset the TEST database and Redis (guarded: refuses any non-test target)
	cd $(API_DIR) && $(TEST_ENV) HELOYU_ALLOW_TEST_REDIS_FLUSH=1 uv run python -m tests.support.reset_db

test-unit: ## Unit and component tests: backend, shared packages, mobile (no services needed)
	cd $(API_DIR) && uv run pytest tests/unit
	pnpm -r test

test-integration: ## Backend + database + Redis + worker integration, and live API contract (test stack)
	$(WITH_TEST_ENV) $(MAKE) --no-print-directory _integration _contract

_integration: test-db-reset
	cd $(API_DIR) && $(TEST_ENV) uv run pytest tests/integration

test-contract: ## Live connectivity/contract check of the shared API client against the test API
	$(WITH_TEST_ENV) $(MAKE) --no-print-directory _contract

_contract:
	HELOYU_API_URL=$(TEST_API_URL) pnpm --filter @heloyu/api-client test:live

test-mobile: ## Mobile component tests (Jest + React Native Testing Library)
	pnpm --filter @heloyu/mobile test

test-mobile-e2e: ## Maestro flows on the Android emulator against the test API (needs emulator + dev build)
	$(WITH_TEST_ENV) scripts/mobile-e2e.sh

test-admin: ## Admin dashboard end-to-end tests (Playwright) against the test API
	$(WITH_TEST_ENV) env TEST_API_URL=$(TEST_API_URL) pnpm --filter @heloyu/admin test:e2e

test-e2e: test-admin test-mobile-e2e ## All end-to-end tests (admin + mobile on the emulator)

test: test-unit test-integration ## Full regression suite that needs no emulator

coverage: ## Unit + integration tests with coverage gates (backend, packages, mobile) and the live contract
	$(WITH_TEST_ENV) $(MAKE) --no-print-directory _coverage-backend _contract
	pnpm --filter './packages/*' test:coverage
	pnpm --filter @heloyu/mobile test:coverage

coverage-backend: ## Backend unit + integration tests with the coverage gate only (test stack)
	$(WITH_TEST_ENV) $(MAKE) --no-print-directory _coverage-backend

_coverage-backend: test-db-reset
	cd $(API_DIR) && $(TEST_ENV) uv run pytest --cov --cov-report=term-missing --cov-report=xml --cov-report=html

check: lint typecheck coverage ## Lint, format, type-check, all tests with coverage gates, admin build
	pnpm build

openapi: ## Regenerate the API contract snapshot used by packages/api-client
	cd $(API_DIR) && uv run python -m tests.support.openapi
	pnpm exec prettier --write packages/api-client/openapi.json
