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
TEST_AUTH_PORT := $(or $(TEST_AUTH_PORT),$(call env-file,TEST_AUTH_PORT),19999)
TEST_MAILPIT_PORT := $(or $(TEST_MAILPIT_PORT),$(call env-file,TEST_MAILPIT_PORT),18025)
TEST_SMTP_PORT := $(or $(TEST_SMTP_PORT),$(call env-file,TEST_SMTP_PORT),11025)
TEST_OAUTH_MOCK_PORT := $(or $(TEST_OAUTH_MOCK_PORT),$(call env-file,TEST_OAUTH_MOCK_PORT),18080)
TEST_S3_PORT := $(or $(TEST_S3_PORT),$(call env-file,TEST_S3_PORT),18333)
export API_PORT POSTGRES_PORT REDIS_PORT
export TEST_POSTGRES_PORT TEST_REDIS_PORT TEST_API_PORT TEST_METRO_PORT TEST_ADMIN_PORT TEST_ADMIN_DOWN_PORT
export TEST_AUTH_PORT TEST_MAILPIT_PORT TEST_SMTP_PORT TEST_OAUTH_MOCK_PORT TEST_S3_PORT

TEST_COMPOSE := $(COMPOSE) -f compose.test.yaml -p heloyu-test
WITH_TEST_ENV := scripts/with-test-env.sh
# Backend settings for the test services. Throwaway test-only credentials (see compose.test.yaml).
TEST_ENV := ENVIRONMENT=test \
	DATABASE_URL=postgresql+asyncpg://heloyu_test:heloyu-test-only@127.0.0.1:$(TEST_POSTGRES_PORT)/heloyu_test \
	REDIS_URL=redis://127.0.0.1:$(TEST_REDIS_PORT)/0 \
	CELERY_BROKER_URL=redis://127.0.0.1:$(TEST_REDIS_PORT)/1 \
	CELERY_RESULT_BACKEND=redis://127.0.0.1:$(TEST_REDIS_PORT)/2 \
	AUTH_URL=http://127.0.0.1:$(TEST_AUTH_PORT) \
	AUTH_PUBLIC_URL=http://localhost:$(TEST_AUTH_PORT) \
	AUTH_JWT_ISSUER=heloyu-auth-test \
	AUTH_OAUTH_PROVIDERS=keycloak \
	AI_PROFILE_PROVIDER=fake \
	SMTP_HOST=127.0.0.1 \
	SMTP_PORT=$(TEST_SMTP_PORT) \
	S3_ENDPOINT_URL=http://127.0.0.1:$(TEST_S3_PORT) \
	S3_ACCESS_KEY=heloyu-test \
	S3_SECRET_KEY=heloyu-test-only \
	S3_BUCKET=heloyu-test \
	TEST_MAILPIT_URL=http://127.0.0.1:$(TEST_MAILPIT_PORT) \
	TEST_OAUTH_MOCK_URL=http://127.0.0.1:$(TEST_OAUTH_MOCK_PORT)
TEST_API_URL := http://127.0.0.1:$(TEST_API_PORT)

.DEFAULT_GOAL := help
.PHONY: help setup auth-keys up down restart ps logs migrate api-test api-lint api-typecheck adb-reverse mobile android admin \
	lint typecheck test check test-env-up test-env-down test-db-reset test-unit test-integration test-mobile \
	test-mobile-e2e test-admin test-e2e test-contract test-changed test-scripts gate release-gate admin-build \
	coverage coverage-backend openapi mobile-preflight test-people test-people-remove \
	_integration _contract _coverage-backend _unit _integration-env _coverage-backend-env _coverage-packages \
	_coverage-mobile _coverage-scripts _coverage-all _check-all _admin-e2e test-e2e-on-stack

help: ## Show available commands
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

setup: ## Install all dependencies and create .env from the example (with fresh local auth keys)
	@test -f .env || cp .env.example .env
	pnpm install --frozen-lockfile
	cd $(API_DIR) && uv sync --locked
	scripts/auth-keys.sh .env

auth-keys: ## Add locally generated auth keys to .env if it has none (never overwrites)
	scripts/auth-keys.sh .env

up: ## Start the local stack (Postgres, Redis, Auth, API, worker, beat, S3, Mailpit)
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

test-people: ## Local dev only: add fictional people who can meet only EMAIL (EMAIL=you@example.com)
	@test -n "$(EMAIL)" || { echo "Usage: make test-people EMAIL=<your local account>"; exit 2; }
	$(COMPOSE) exec api python -m heloyu.cli test-people --email "$(EMAIL)"

test-people-remove: ## Local dev only: show, then remove, the test people and what exists only because of them
	$(COMPOSE) exec api python -m heloyu.cli test-people-remove $(if $(YES),--yes,)

api-test: ## Run backend unit tests (no services needed)
	cd $(API_DIR) && uv run pytest tests/unit

# Lint, type checks and the admin build are not timing-sensitive: they run at lower CPU priority so that, when
# `make check` runs everything in parallel, test suites (and their timeouts) get the CPU first.
NICE := nice -n 10

api-lint: ## Lint and format-check the backend
	cd $(API_DIR) && $(NICE) uv run ruff check . && $(NICE) uv run ruff format --check .

api-typecheck: ## Type-check the backend
	cd $(API_DIR) && $(NICE) uv run mypy

# The emulator reaches Metro and the API through adb reverse tunnels on localhost.
mobile-env = EXPO_PUBLIC_API_URL=http://localhost:$(API_PORT) REACT_NATIVE_PACKAGER_HOSTNAME=localhost

AUTH_PORT := $(or $(AUTH_PORT),$(call env-file,AUTH_PORT),9999)

adb-reverse:
	adb reverse tcp:8081 tcp:8081
	adb reverse tcp:$(API_PORT) tcp:$(API_PORT)
	adb reverse tcp:$(AUTH_PORT) tcp:$(AUTH_PORT)

mobile: adb-reverse ## Start Metro for the installed development build
	$(mobile-env) pnpm --filter @heloyu/mobile start

android: adb-reverse ## Build and install the Android development build on the running emulator, then start Metro
	$(mobile-env) pnpm --filter @heloyu/mobile android

admin: ## Start the admin dashboard in development mode (port 3001)
	API_URL=http://localhost:$(API_PORT) pnpm --filter @heloyu/admin dev

lint: api-lint ## Lint everything (and check formatting)
	$(NICE) pnpm lint
	$(NICE) pnpm format:check

typecheck: api-typecheck ## Type-check everything
	$(NICE) pnpm typecheck

# ---------------------------------------------------------------------------------------------------------
# Testing (docs/testing.md). Test runs never touch the development stack or its data.

test-env-up: ## Start the isolated test stack (test Postgres, Redis, API) and leave it running
	KEEP_TEST_ENV=1 $(WITH_TEST_ENV) true

test-env-down: ## Stop the isolated test stack and discard its data
	$(TEST_COMPOSE) --profile e2e down -v --remove-orphans

test-db-reset: ## Reset the TEST database and Redis (guarded: refuses any non-test target)
	cd $(API_DIR) && $(TEST_ENV) HELOYU_ALLOW_TEST_REDIS_FLUSH=1 uv run python -m tests.support.reset_db

# Parallel jobs for this machine: min(CPUs/2, available GiB/2, 6). Override with HELOYU_JOBS=n.
JOBS := $(shell scripts/parallelism.sh)
PARALLEL := $(MAKE) --no-print-directory -j$(JOBS) --output-sync=target
# Non-device gates reuse an earlier success for the identical tree + environment (FORCE=1 / RELEASE=1 rerun).
STAMP := scripts/test-stamp.sh

test-changed: ## Tier 1: only the checks affected by your changes (BASE=origin/main for a branch, DRY_RUN=1, E2E=1)
	@node scripts/affected.mts

test-unit: ## Unit and component tests: backend, shared packages, mobile, scripts (no services needed)
	@$(STAMP) test-unit test check coverage -- $(MAKE) --no-print-directory _unit

_unit:
	cd $(API_DIR) && uv run pytest tests/unit
	pnpm --filter './packages/*' test
	pnpm --filter @heloyu/mobile test --maxWorkers=$(JOBS)
	node --test scripts/*.test.mts

test-scripts: ## Tests of the test tooling (affected-test selection)
	node --test scripts/*.test.mts

test-integration: ## Backend + database + Redis + worker integration, and live API contract (test stack)
	@$(STAMP) test-integration test check coverage -- $(MAKE) --no-print-directory _integration-env

_integration-env:
	$(WITH_TEST_ENV) sh -c '$(MAKE) --no-print-directory _integration && $(MAKE) --no-print-directory _contract'

# Integration tests run on PYTEST_WORKERS pytest-xdist workers, each with its own test database and Redis database
# (tests/support/workers.py); tests marked `serial` (the shared Celery broker) run alone afterwards.
PYTEST_WORKERS := $(or $(PYTEST_WORKERS),$(shell n=$(JOBS); [ "$$n" -gt 4 ] && n=4; echo $$n))
XDIST := -n $(PYTEST_WORKERS) -m 'not serial'
# pytest exits 5 when a selection has no tests (e.g. no serial test among the chosen files).
NO_TESTS_OK := || [ $$? -eq 5 ]

_integration: test-db-reset
	cd $(API_DIR) && $(TEST_ENV) HELOYU_ALLOW_TEST_REDIS_FLUSH=1 uv run pytest tests/integration $(XDIST)
	cd $(API_DIR) && $(TEST_ENV) uv run pytest tests/integration -m serial

test-integration-only: ## Chosen integration test files on the test stack, plus the live contract (TESTS="tests/integration/test_x.py …"; used by test-changed)
	@test -n "$(TESTS)" || { echo 'TESTS="tests/integration/test_….py …" is required' >&2; exit 2; }
	$(WITH_TEST_ENV) sh -c '$(MAKE) --no-print-directory _integration-only && $(MAKE) --no-print-directory _contract'

_integration-only: test-db-reset
	cd $(API_DIR) && $(TEST_ENV) HELOYU_ALLOW_TEST_REDIS_FLUSH=1 uv run pytest $(TESTS) $(XDIST) $(NO_TESTS_OK)
	cd $(API_DIR) && $(TEST_ENV) uv run pytest $(TESTS) -m serial $(NO_TESTS_OK)

test-contract: ## Live connectivity/contract check of the shared API client against the test API
	$(WITH_TEST_ENV) $(MAKE) --no-print-directory _contract

# Resets (and so migrates) the test database first: on a fresh stack, as in CI, there would be no schema.
_contract: test-db-reset
	HELOYU_API_URL=$(TEST_API_URL) HELOYU_MAILPIT_URL=http://127.0.0.1:$(TEST_MAILPIT_PORT) pnpm --filter @heloyu/api-client test:live

test-mobile: ## Mobile component tests (Jest + React Native Testing Library)
	pnpm --filter @heloyu/mobile test

# The admin production build, rebuilt only when its inputs change. API_URL is read at `next start`, so one build
# serves every environment (dev, test, "API down").
ADMIN_BUILD := apps/admin/.next/BUILD_ID
ADMIN_BUILD_INPUTS := $(shell git ls-files -co --exclude-standard apps/admin packages 2>/dev/null | \
	grep -vE '^apps/admin/(e2e/|playwright\.config\.ts|AGENTS\.md)|\.test\.ts$$' | \
	while read -r f; do [ -e "$$f" ] && echo "$$f"; done | sed 's/ /\\ /g') pnpm-lock.yaml
$(ADMIN_BUILD): $(ADMIN_BUILD_INPUTS)
	NEXT_TELEMETRY_DISABLED=1 $(NICE) pnpm --filter @heloyu/admin build
	@touch $@

admin-build: $(ADMIN_BUILD) ## Build the admin for production (skipped when nothing it uses changed)

mobile-preflight: ## Check adb, the emulator and the dev build in seconds, before any e2e setup
	@scripts/mobile-preflight.sh

# End-to-end suites always run fresh: they are never stamped or reused.
test-mobile-e2e: mobile-preflight ## Maestro flows on the emulator against the test API (FLOWS="a b", TAGS=, E2E_CLEAN=1)
	TEST_E2E=1 $(WITH_TEST_ENV) env PREFLIGHT_DONE=1 scripts/mobile-e2e.sh

test-admin: admin-build ## Admin dashboard end-to-end tests (Playwright) against the test API
	TEST_E2E=1 $(WITH_TEST_ENV) $(MAKE) --no-print-directory _admin-e2e

_admin-e2e: test-db-reset
	@# The test environment lets the staff tests create staff and fictional reports (test stack only, guarded).
	env $(TEST_ENV) TEST_API_URL=$(TEST_API_URL) NEXT_TELEMETRY_DISABLED=1 pnpm --filter @heloyu/admin test:e2e

# One test stack for both suites. They run one after the other (each after a guarded test-db-reset), because
# future flows change state. Nothing overlaps the Metro bundle or the device run (that starved the emulator).
test-e2e: mobile-preflight ## All end-to-end tests (admin, then mobile on the emulator), always fresh
	TEST_E2E=1 $(WITH_TEST_ENV) env PREFLIGHT_DONE=1 BEFORE_FLOWS="$(MAKE) --no-print-directory admin-build _admin-e2e" \
		scripts/mobile-e2e.sh

test: ## Full regression suite that needs no emulator (unit + integration; reuses a passed check)
	@$(STAMP) test check -- $(PARALLEL) _unit _integration-env

coverage: ## Unit + integration tests with coverage gates (backend, packages, mobile, scripts) and the live contract
	@$(STAMP) coverage check -- $(PARALLEL) _coverage-all

_coverage-all: _coverage-backend-env _coverage-packages _coverage-mobile _coverage-scripts

# In sequence, not in parallel: the backend suite resets the test database, which the live contract uses.
_coverage-backend-env:
	$(WITH_TEST_ENV) sh -c '$(MAKE) --no-print-directory _coverage-backend && $(MAKE) --no-print-directory _contract'

_coverage-packages:
	pnpm --filter './packages/*' test:coverage

_coverage-mobile:
	pnpm --filter @heloyu/mobile test:coverage --maxWorkers=$(JOBS)

_coverage-scripts:
	node --test --experimental-test-coverage --test-coverage-lines=80 --test-coverage-branches=80 \
		--test-coverage-functions=80 --test-coverage-include='scripts/**' \
		--test-coverage-exclude='scripts/**/*.test.mts' scripts/*.test.mts

coverage-backend: ## Backend unit + integration tests with the coverage gate only (test stack)
	$(WITH_TEST_ENV) $(MAKE) --no-print-directory _coverage-backend

_coverage-backend: test-db-reset
	cd $(API_DIR) && $(TEST_ENV) HELOYU_ALLOW_TEST_REDIS_FLUSH=1 uv run pytest --cov --cov-report= --cov-fail-under=0 $(XDIST)
	cd $(API_DIR) && $(TEST_ENV) uv run pytest --cov --cov-append --cov-report=term-missing --cov-report=xml --cov-report=html -m serial
	cd $(API_DIR) && uv run python -m tests.support.critical_coverage

check: ## Tier 2: lint, format, types, all tests with coverage gates, admin build (in parallel; reused if passed)
	@$(STAMP) check -- $(PARALLEL) _check-all

_check-all: lint typecheck _coverage-all admin-build

gate: mobile-preflight ## Tier 3 (milestone): check + every end-to-end suite, on one test stack
	$(WITH_TEST_ENV) $(MAKE) --no-print-directory check test-e2e-on-stack

release-gate: ## Release: like gate, but every gate runs fresh (no reuse)
	$(MAKE) --no-print-directory gate RELEASE=1

# The gate's stack ran check without the test worker (integration tests bring their own); end to end needs it.
test-e2e-on-stack:
	$(TEST_COMPOSE) --profile e2e up -d --wait --quiet-pull worker-test beat-test
	env PREFLIGHT_DONE=1 BEFORE_FLOWS="$(MAKE) --no-print-directory admin-build _admin-e2e" scripts/mobile-e2e.sh

openapi: ## Regenerate the API contract snapshot used by packages/api-client
	cd $(API_DIR) && uv run python -m tests.support.openapi
	pnpm exec prettier --write packages/api-client/openapi.json
