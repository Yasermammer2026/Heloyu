# Testing

How Heloyu is tested, and what "done" means for a feature. The rules themselves are in the root [AGENTS.md](../AGENTS.md).

## Architecture

| Layer                 | Tool                                         | Runs against                                | Command                 |
| --------------------- | -------------------------------------------- | ------------------------------------------- | ----------------------- |
| Backend unit          | pytest, pytest-asyncio, HTTPX (ASGI)         | in-process app, fakes; no services          | `make test-unit`        |
| Backend integration   | pytest + real PostgreSQL, Redis, Celery      | isolated test stack (`compose.test.yaml`)   | `make test-integration` |
| API contract (static) | pytest + `node --test`                       | `packages/api-client/openapi.json` snapshot | `make test-unit`        |
| API contract (live)   | `node --test` (`@heloyu/api-client`)         | running test API                            | `make test-contract`    |
| Shared packages       | `node --test` (Node's built-in runner)       | in-process                                  | `make test-unit`        |
| Mobile components     | Jest (`jest-expo`), React Native Testing Lib | in-process, mocked native modules and API   | `make test-mobile`      |
| Mobile end to end     | Maestro                                      | Android emulator → test Metro → test API    | `make test-mobile-e2e`  |
| Admin end to end      | Playwright (Chromium)                        | `next build` + `next start` → test API      | `make test-admin`       |
| Coverage              | pytest-cov, Jest, Node test coverage         | all of the above except end to end          | `make coverage`         |

### Isolation from development data

Tests never touch the development stack (`compose.yaml`, project `heloyu`) or its volumes:

- **Separate stack.** `compose.test.yaml` runs as project `heloyu-test` with its own network, no named volumes (PostgreSQL data in `tmpfs`, Redis without persistence) and throwaway test-only credentials. `make test-env-down` discards everything.
- **Separate ports.** All configurable (see below); the wrapper refuses to start if a test port equals a development port or another test port.
- **Unit tests cannot reach any service.** Outside `ENVIRONMENT=test`, `services/api/tests/conftest.py` points every service URL at a closed local port before the app is imported, so even an exported `DATABASE_URL` can't leak in. Mobile Jest replaces `fetch` with one that fails on any unmocked request.
- **Destructive operations are double-guarded.** `make test-db-reset` drops and recreates the test schema, runs migrations and `FLUSHDB`s the test Redis databases. PostgreSQL and Redis have independent guards (`services/api/tests/support/safety.py`), each called right before its own destructive command. Each requires `ENVIRONMENT=test`, a local host, the configured test port (which must differ from the dev port). PostgreSQL also requires a `*_test` database name, re-checked on the server with `current_database()`; Redis also requires the explicit opt-in `HELOYU_ALLOW_TEST_REDIS_FLUSH=1`. Unit tests prove that each guard rejects development and production-like targets.
- **End-to-end tests use the test API.** Playwright servers get `API_URL` = test API. The Maestro run starts a separate Metro (`TEST_METRO_PORT`) whose bundle has `EXPO_PUBLIC_API_URL` = test API, so the development Metro (8081) and API are untouched.

## Directory conventions

```
services/api/tests/
  conftest.py              root fixtures; isolates unit tests from real services
  unit/                    no services; fakes via FastAPI dependency_overrides
  integration/             real test Postgres/Redis/Celery; every module sets pytestmark = integration
    conftest.py            fails (never skips) if the test stack is missing
  support/                 safety guards, reset_db, seed helpers, OpenAPI export
packages/<name>/src/*.test.ts         shared package tests (node --test)
packages/api-client/src/contract.test.ts   client ↔ OpenAPI snapshot
packages/api-client/src/index.live.ts      live check against a running API (only via make)
apps/mobile/src/**/__tests__/*.test.ts(x)  Jest + RNTL, next to the code under test
apps/mobile/.maestro/*.yaml                Maestro flows; shared steps in .maestro/subflows/
apps/admin/e2e/*.spec.ts                   Playwright specs
```

New backend modules mirror the source tree: `src/heloyu/modules/<module>/` → `tests/unit/<module>/` and `tests/integration/<module>/`.

## Commands

```bash
make test-unit          # backend unit, shared packages, mobile Jest — no services needed
make test-integration   # starts the test stack, resets it, backend integration + live API contract, stops it
make test-contract      # live API-client contract against the test API
make test-mobile        # mobile Jest + React Native Testing Library
make test-admin         # admin Playwright (builds the admin, starts the test stack)
make test-mobile-e2e    # Maestro on the emulator (needs emulator + installed dev build)
make test               # test-unit + test-integration: full regression suite without a device
make test-e2e           # test-admin + test-mobile-e2e
make coverage           # every unit + integration suite with coverage gates
make coverage-backend   # backend only (used by CI)
make check              # lint, format, types, coverage gates, admin build

make test-env-up        # start the test stack and keep it running (debugging)
make test-env-down      # stop it and discard its data
make test-db-reset      # guarded reset of the TEST database and Redis
make openapi            # regenerate packages/api-client/openapi.json after an intended API change
```

Every target that needs the test stack starts it through `scripts/with-test-env.sh`, which stops it again on success, failure or Ctrl-C. If the stack was already running (for example after `make test-env-up`), it is left running. Set `KEEP_TEST_ENV=1` to keep a stack the wrapper started. `scripts/mobile-e2e.sh` likewise stops its Metro and removes its `adb reverse` tunnels on exit.

Single tests: `cd services/api && uv run pytest tests/unit/test_safety.py -k redis`; `pnpm --filter @heloyu/mobile test -- -t "language"`; `pnpm --filter @heloyu/admin exec playwright test -g "Arabic"` (with `make test-env-up` first); `~/.maestro/bin/maestro test apps/mobile/.maestro/foundation.yaml -e METRO_URL=…`.

### Test ports

Set any of these in `.env` (or the environment) if they clash. Defaults sit below 32768, outside the Linux and Windows ephemeral port ranges, because Docker Desktop silently skips publishing a port the host is using as an outgoing port.

| Variable               | Default | Used by                                       |
| ---------------------- | ------- | --------------------------------------------- |
| `TEST_POSTGRES_PORT`   | 25432   | test PostgreSQL                               |
| `TEST_REDIS_PORT`      | 26379   | test Redis                                    |
| `TEST_API_PORT`        | 18000   | test API (Playwright, Maestro, live contract) |
| `TEST_METRO_PORT`      | 8082    | test Metro for Maestro                        |
| `TEST_ADMIN_PORT`      | 3101    | admin under test, wired to the test API       |
| `TEST_ADMIN_DOWN_PORT` | 3102    | admin under test, wired to an unreachable API |

## Fixtures and test data

- `client` (root conftest): HTTPX client on the in-process app (ASGI transport, no network).
- Integration (`tests/integration/conftest.py`): `test_settings` (session; fails with instructions if the stack is missing or not a test target), `engine`, `db_session` (inside a transaction that is always rolled back), `redis_client` + `key_prefix` (keys under a unique per-test prefix are deleted afterwards), `free_port` (a port with nothing listening, for failure tests). Cached engines and Redis clients are reset around each test.
- Deterministic data (`tests/support/seed.py`): `stable_uuid(name)` (UUIDv5), `seeded_random()`, `FIXED_NOW`, and a `SEEDERS` registry that business modules add to. There is no business data yet.
- Mocking: FastAPI `dependency_overrides` for backend dependencies; `httpx.MockTransport` for outbound HTTP when integrations arrive; `jest.mock` for mobile modules (`@/lib/api`, native modules in `apps/mobile/jest.setup.ts`). Third-party services (AI, payments, push, email) are always mocked in automated tests. Mailpit can capture email in local integration tests.

## Coverage requirements

- Gates: **80%** lines/branches/functions for shared packages (Node) and mobile (Jest); **80%** combined line+branch for the backend (`[tool.coverage.report] fail_under`). CI enforces the same gates.
- Critical logic (authentication, matching, permissions, privacy, safety) needs every branch and denial path tested, well above the gate.
- What is excluded, and why: test files themselves; `if TYPE_CHECKING:` and `if __name__ == "__main__":` blocks (backend). Nothing else. Application code is never excluded to reach a gate.
- Reports: `services/api/coverage/html/index.html`, `services/api/coverage/coverage.xml`, `apps/mobile/coverage/lcov-report/index.html`, plus terminal summaries.
- The admin has no unit-coverage metric yet. It is covered end to end by Playwright. Add unit tests (and a gate) when it gains logic beyond rendering.

## CI quality gates (`.github/workflows/ci.yml`)

| Job       | Gates                                                                                                 |
| --------- | ----------------------------------------------------------------------------------------------------- |
| `js`      | Prettier, ESLint, TypeScript, shared-package and mobile tests with coverage gates, admin build        |
| `python`  | ruff (lint + format), mypy (strict), all backend unit + integration tests on the test stack, 80% gate |
| `e2e`     | Live API contract and Playwright admin tests (EN/AR, API down) against the test stack                 |
| `compose` | Both compose files validate; dev stack builds and `/health/ready` answers                             |

Coverage and Playwright reports are uploaded as artifacts. Maestro is not run in CI (it needs an Android emulator and a development build); run `make test-mobile-e2e` locally before merging mobile changes.

## Feature completion criteria

A feature is done only when all of these are true:

1. Acceptance criteria were written before implementation and each one is covered by a test.
2. Unit, integration and (for user-facing work) end-to-end tests cover success, invalid input, edge cases, permissions and failures.
3. A bug fix includes a regression test that failed before the fix.
4. `make check` passes locally, and `make test-e2e` passes for user-facing changes.
5. The feature works manually on the Android emulator in English (LTR) and Arabic (RTL), and matches Heloyu Design V3.
6. The API contract snapshot is current (`make openapi`) and the client is updated to match.
7. The dev stack, admin and mobile development build still run.
8. Test results are reported as executed: counts, failures, skips, and anything not run.

## Troubleshooting

- **"Integration tests need ENVIRONMENT=test" / "Test PostgreSQL/Redis unreachable":** run them through `make test-integration`, or `make test-env-up` first. Integration tests fail on purpose instead of skipping.
- **"Port conflict" / "Test redis is not reachable on 127.0.0.1:…":** another process holds the port (on WSL this can be a Windows process using it as an outgoing port). Set a different `TEST_*_PORT` in `.env`.
- **A connection to a closed localhost port hangs for ~20 s (WSL mirrored networking):** this is why the Playwright servers listen on `[::1]`, where closed ports are refused at once. Use short timeouts in failure tests.
- **`adb` hangs:** the Windows ADB server is stuck. In PowerShell: `adb kill-server; adb start-server`. If that also hangs, end `adb.exe` in Task Manager and run `adb start-server`. Check with `adb devices`.
- **Maestro:** install it once with the official release (`~/.maestro/bin/maestro`; the e2e script looks there). Failure screenshots and logs are in `~/.maestro/tests/<timestamp>/`. The flows dismiss the development client's first-run sheet and developer menu, pre-grant its "nearby devices" permission, and tap the language toggle on its leading edge because the dev client's floating tools button covers its right side.
- **Maestro can't find the app:** run `make android` once to install the development build.
- **After Maestro the dev app shows the launcher:** it was last connected to the test Metro, which has stopped. Run `make mobile` and select the development server, or reopen the app.
- **Playwright browser missing:** `pnpm --filter @heloyu/admin exec playwright install chromium`.
- **Stale test stack after an interrupted run:** `make test-env-down`.
- **OpenAPI contract test fails:** the API changed. If intended, run `make openapi` and update `packages/api-client` to match.
