# Testing

How Heloyu is tested, and what "done" means for a feature. The rules themselves are in the root [AGENTS.md](../AGENTS.md).

## Architecture

| Layer                 | Tool                                                                | Runs against                                | Command                 |
| --------------------- | ------------------------------------------------------------------- | ------------------------------------------- | ----------------------- |
| Backend unit          | pytest, pytest-asyncio, HTTPX (ASGI)                                | in-process app, fakes; no services          | `make test-unit`        |
| Backend integration   | pytest + real PostgreSQL, Redis, Celery, GoTrue, Mailpit, mock OIDC | isolated test stack (`compose.test.yaml`)   | `make test-integration` |
| API contract (static) | pytest + `node --test`                                              | `packages/api-client/openapi.json` snapshot | `make test-unit`        |
| API contract (live)   | `node --test` (`@heloyu/api-client`)                                | running test API                            | `make test-contract`    |
| Shared packages       | `node --test` (Node's built-in runner)                              | in-process                                  | `make test-unit`        |
| Mobile components     | Jest (`jest-expo`), React Native Testing Lib                        | in-process, mocked native modules and API   | `make test-mobile`      |
| Mobile end to end     | Maestro                                                             | Android emulator → test Metro → test API    | `make test-mobile-e2e`  |
| Admin end to end      | Playwright (Chromium)                                               | `next build` + `next start` → test API      | `make test-admin`       |
| Coverage              | pytest-cov, Jest, Node test coverage                                | all of the above except end to end          | `make coverage`         |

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
apps/mobile/src/**/__tests__/*.test.ts(x)  Jest + RNTL, next to the code under test (never under src/app: see below)
apps/mobile/src/__tests__/routes/          tests for the route files in src/app
apps/mobile/src/test-support/              shared Jest helpers (setRTLLayout, switchToArabic); excluded from coverage
apps/mobile/.maestro/*.yaml                Maestro flows; shared steps in .maestro/subflows/
apps/admin/e2e/*.spec.ts                   Playwright specs
scripts/*.test.mts                         tests of the test tooling (affected-test selection; node --test)
```

Expo Router turns every file under `apps/mobile/src/app/` into a route, `__tests__` folders included, so route tests live in `src/__tests__/routes/` and import `@/app/...`.

### Design system (mobile)

- Components in `apps/mobile/src/ui/` are tested in `src/ui/__tests__/`: render, accessibility role and label, disabled/loading, minimum touch target (48 dp via size or `hitSlop`), and RTL. RTL tests call `setRTLLayout()` and `switchToArabic()` from `src/test-support/rtl.ts`, which reset after each test.
- Large text: rows stack and labels wrap from a system font scale of 150% (`LARGE_TEXT_SCALE`). The React Native Jest preset reports `fontScale: 2` by default, so tests for normal-size layout set `useWindowDimensions` explicitly.
- Colour contrast is checked in `packages/design-tokens/src/index.test.ts` (`contrastPairs`, WCAG 2.2): a new text/background pair needs an entry there.
- Icons are imported per icon through `@/ui/icons` (lint rule `no-restricted-imports`): Metro does not tree-shake, and the `lucide-react-native` barrel would bundle every icon.
- The dev-only showcase (`src/app/(dev)/showcase.tsx` → `src/dev/`) is guarded twice: the route redirects unless `__DEV__`, and `metro.config.js` replaces every module under `src/dev/` with an empty module in production bundles (tested in `src/__tests__/metro-config.test.ts`). `.maestro/design-system.yaml` drives it on the emulator in English and Arabic.

New backend modules mirror the source tree: `src/heloyu/modules/<module>/` → `tests/unit/<module>/` and `tests/integration/<module>/`.

## Fast workflow and tiers

Run the smallest set of tests that proves a change, and leave the full suites to the gates where they belong. This applies to every phase.

| Tier                | When                               | Command                                                                                      |
| ------------------- | ---------------------------------- | -------------------------------------------------------------------------------------------- |
| 1 Inner loop        | after each edit                    | `make test-changed`                                                                          |
| 2 Step/feature done | before reporting a step or feature | `make check`, plus `make test-mobile-e2e FLOWS="…"` / `make test-admin` for user-facing work |
| 3 Milestone         | milestone closeout                 | `make gate` (check + admin and mobile end to end, every flow, one test stack)                |
| Release             | release validation                 | `make release-gate` (like gate; nothing reused)                                              |

### Tier 1: affected tests (`make test-changed`)

`scripts/affected.mts` maps the changed files to the checks that cover them. Changed files are the working tree against `BASE` (default `HEAD`; use `BASE=origin/main` for a whole branch) plus untracked files.

- **Always:** Prettier on the changed files.
- **Backend:** ruff and mypy, plus unit tests. Integration tests and the live contract also run on the test stack when anything outside `tests/unit/` changed, selected by module:
  - each integration file declares the modules it exercises with `pytest.mark.covers("auth", "accounts")`;
  - a change in `src/heloyu/modules/<m>/` runs the files covering `<m>` or any module importing it, directly or not (an import scan of `src/heloyu/modules/`), through `make test-integration-only TESTS="…"`;
  - a changed integration file runs that file;
  - `core/`, `infrastructure/`, `models.py`, `main.py`, migrations, `conftest.py`, `tests/support/` and backend settings still run every integration test, and so does a module no file covers.
- **Shared package:** its lint, types and tests, plus the whole mobile suite and admin lint/types, because both import it. The API client also gets the live contract. `jest --findRelatedTests` was tried on a package file and found no mobile tests (Jest does not follow the workspace imports), so the whole mobile suite stays.
- **Mobile source:** types, ESLint on the changed files, and `jest --findRelatedTests` on them. Deleted files or mobile configuration run the whole mobile suite.
- **Admin:** lint and types. It prints a reminder for `make test-admin`, or runs it with `E2E=1`.
- **Maestro flows and mobile UI:** prints the affected flows, for example `make test-mobile-e2e FLOWS="design-system"`. The device is never driven automatically.
  - Flows are read from `apps/mobile/.maestro/` (without `config.yaml` and the on-demand `screenshots-*`).
  - Feature folders and route files map to the flows that use them (`FEATURE_FLOWS` and `ROUTE_FLOWS` in `scripts/affected.mts`). A subflow or script maps to the flows that run it, directly or through other subflows. `src/ui/` and `src/dev/` map to `design-system`; `lib/`, `providers/`, the root layouts and anything unlisted map to every flow.
  - A script test fails if a feature folder or a flow has no mapping, or if an integration file declares no module.
- **`scripts/`:** the script tests.
- **Fallback to `make check`:** shared configuration (root `package.json`, lockfiles, Makefile, compose files, CI, Docker, tsconfig, lint/format config, the test wrappers) or any path it can't classify. An unknown change is never under-tested.

`DRY_RUN=1 make test-changed` prints the plan without running it. Tier 1 is a development aid: it never replaces tier 2 before reporting a step.

### Tier 2 and 3: gates, reuse and parallelism

**Result reuse (`scripts/test-stamp.sh`).** `check`, `test`, `test-unit`, `test-integration` and `coverage` record a stamp in `.cache/test-results/` when they pass.

- **Key:** the exact working tree (a hash of tracked and untracked files, honouring `.gitignore`, computed with a temporary index so staging is untouched) plus an environment fingerprint:
  - Node, pnpm, uv, Python and Docker versions;
  - image IDs of the test stack's base images (Postgres, Redis, the API's Python and uv images);
  - the non-secret port settings.

  Lockfiles are part of the tree. No `.env` content, secret or credential is read into the key or written to a stamp.

- **Reuse:** the same gate again on an identical key prints `REUSED … passed at <time>` and runs nothing. A passed `check` also satisfies `test`, `test-unit`, `test-integration` and `coverage`, which are subsets of it. Fresh runs print `FRESH` and then `PASSED` or `FAILED`.
- **When stamps are written:** a stamp is written atomically, and only if the command exited 0 and no file changed while it ran. A failed or interrupted run never writes one.
- **Never reused:** end-to-end suites (`test-admin`, `test-mobile-e2e`, `test-e2e`). They always run fresh. `FORCE=1`, `RELEASE=1` (`make release-gate`) and CI (`CI=true`) ignore stamps.
- **Limits:** a stamp can't see state outside the key, such as a changed `.env` value other than ports, or a damaged `node_modules`. If in doubt, use `FORCE=1`.

**Parallelism.** `check`, `coverage` and `test` run their independent parts at the same time with `make -j`:

- lint;
- types;
- backend coverage on the test stack;
- package coverage;
- mobile coverage;
- script coverage;
- the admin build.

The job count, also passed as Jest `--maxWorkers`, comes from `scripts/parallelism.sh`: min(CPUs/2, available GiB/2, 6). Override it with `HELOYU_JOBS=n`.

Lint, type checks and the admin build run at lower CPU priority (`nice -n 10`): each of those jobs starts several processes itself, so without it the CPUs are oversubscribed and timing-sensitive tests slow down. On 2026-12-19, before this was added, the 1.2 s showcase render test hit Jest's 5 s timeout under a parallel `make check`. Test timeouts are never raised to compensate for load.

Only work that uses no shared state runs concurrently. Backend integration tests and the live contract are the only suites that use the test database and Redis, and they run in one job.

**Parallel integration tests (pytest-xdist).** Inside that job, the integration tests run on `PYTEST_WORKERS` workers (min(4, jobs); override with `PYTEST_WORKERS=n`):

- Worker `gwN` uses its own database `heloyu_gwN_test` (created, reset, migrated and seeded when the worker starts) and Redis database `4 + N`, prepared by `tests/support/workers.py` behind the same guards as `make test-db-reset`, plus a check that the name is a worker name (unit-tested in `tests/unit/test_workers.py`).
- GoTrue, Mailpit and S3 stay shared: tests use unique addresses and object keys there.
- Tests marked `serial` run alone afterwards: the Celery broker test (one shared broker), and the refresh-token reuse test (under parallel load GoTrue sometimes no longer finds a refresh token two rotations old, so its replay can't end the family).
- Parametrised tests must produce the same ids in every worker: no random values at collection time.
- Coverage is combined across workers and the serial pass (`--cov-append`); the gates read the total.
- Kept after three full runs in a row passed (see Measured timings).
- Each worker's database keeps the rows earlier tests made. Modules whose tests make matchable people use the `retire_new_people` fixture (`tests/integration/conftest.py`): afterwards their requests are cancelled and their accounts restricted, so leftovers never crowd a later test's pair out of the top 50 or the pass's first 200. GitHub runs two workers, so check matching changes with `PYTEST_WORKERS=2 make coverage-backend` too.

**End to end.** The test stack's `worker-test` and `beat-test` (Compose profile `e2e`) run only for the end-to-end suites (`TEST_E2E=1`, set by `make test-admin`, `test-mobile-e2e` and `test-e2e`), so introductions expire and e-mails go out as in development; unit and integration runs never have a worker. `make test-e2e` (and `gate`) starts one test stack, runs the admin suite, then the Maestro flows, each after a guarded `test-db-reset`. Nothing overlaps the device run: the admin suite finishes before the test Metro starts and builds its bundle. On 2026-12-19, overlapping them on a host with about 2 GB free starved the emulator: the app hit an ANR, and Docker Desktop restarted.

The suites stay sequential because future auth, onboarding and moderation flows will change state. To run e2e suites in parallel later, give each suite its own stack (database, Redis and API). State-changing tests must create their own uniquely named fixtures and never depend on another test's data.

**Admin build.** `apps/admin/.next/BUILD_ID` is a Make file target that depends on the admin and package sources and the lockfile. `check`, `test-admin` and `test-e2e` share one build, and it is rebuilt only when an input changes. `API_URL` is read at `next start`, so one build serves every environment.

### Maestro run

`make test-mobile-e2e` (and `test-e2e`, `gate`) works in this order:

1. **Preflight** (`scripts/mobile-preflight.sh`, about 2 s), before the test stack starts. It fails within 10 s if adb doesn't answer (a hung Windows ADB server), if no device or more than one is online, or if the dev build is missing. It warns when the emulator has under 1.5 GB of free memory. It fails when the Windows host has under 3 GB available (`E2E_MIN_HOST_MEMORY_MIB`; override with `E2E_LOW_MEMORY_OK=1`), because a paged-out emulator gives ANRs and untrustworthy runs. It never uses `adb root` and never resets the emulator.
2. **Test Metro** on `TEST_METRO_PORT`. If the port is already in use, the run fails and names the owner; an existing server is never reused.
3. **Bundle cache.** The bundle has its own persistent cache at `node_modules/.cache/metro-test-<hash of the test API URL>` (`EXPO_METRO_CACHE_OUTPUT_DIR`), separate from the development cache. Repeat runs skip the cold rebuild that `--clear` used to force every time. `E2E_CLEAN=1` rebuilds from scratch.
4. **Bundle prefetch** before the first flow, so cold start doesn't wait for bundling.
5. **Flows:** every flow by default, `FLOWS="foundation design-system"` for chosen flows, or `TAGS=smoke` by tag.

**Ready accounts.** Flows that don't test sign-up or onboarding (`profile`, `safety`, and the Phase 4 flows) start from a ready account. `scripts/ready-account.js` registers, reads the code from the test Mailpit, verifies and completes onboarding through the real test API (the same calls the app makes; loopback test services only), and the flow then signs in on the real screen. Sign-up and onboarding stay covered through the screens by `auth-email`, `auth-arabic`, `onboarding`, `campus` (its invite starts before sign-up) and `journey`.

Flows synchronise on conditions only (visible text, test IDs, `waitForAnimationToEnd`), never on fixed sleeps.

Maestro installs its driver on each run and removes it afterwards, about 7 s; there is no installed driver to reuse. Most of a flow's time is device interaction: cold start, about 70 s on the first flow, and deterministic scrolling. That is deliberate (see Troubleshooting).

### Measured timings

Wall-clock seconds on the development machine (WSL2, 14 CPUs, 2026-12-19). Before = the previous Makefile; after = this workflow. Each was measured once, and the run also served as validation.

| What                                                          | Before                                    | After                                        |
| ------------------------------------------------------------- | ----------------------------------------- | -------------------------------------------- |
| `make check`, fresh                                           | 51                                        | 49–51 (parallel)                             |
| `check` + `test` + `coverage` (the usual "run everything")    | 112 (51 + 35 + 26)                        | 52 (51 + 1 + 1; the subsets are `REUSED`)    |
| `make check` again on an identical tree                       | 51                                        | 1.1 (`REUSED`)                               |
| `make test-unit` / `make test-integration` after `check`      | 14.5 / 52.4                               | 1.0 / 1.0 (`REUSED`)                         |
| Tier 1, one backend unit-test file                            | 14.5 (`make test-unit`)                   | 2.1                                          |
| Tier 1, one mobile component file (types, lint, related Jest) | 51 (`make check`, the only full check)    | 28                                           |
| e2e with a hung ADB server                                    | failed after the test stack start (30–60) | 10 (preflight, nothing started)              |
| e2e with too little host memory                               | ran about 10 min, then ANR                | 2 (preflight refuses)                        |
| `make test-admin`                                             | 31.4 (with `next build`)                  | build skipped when unchanged                 |
| Maestro: test Metro start to bundle ready                     | cold rebuild every run (`--clear`)        | 4 (warm test cache)                          |
| Maestro flows (design-system / language-switch)               | 170 / 53                                  | 143 / 42                                     |
| Maestro, rerun only the affected flows                        | not possible (all flows)                  | `FLOWS=…`: 219 total for 2 flows incl. stack |

**2026-12-22 (Phase 4, slice 4.0)**, same machine:

| What                                  | Before                  | After                                                             |
| ------------------------------------- | ----------------------- | ----------------------------------------------------------------- |
| `make check`, fresh                   | 5 min 23 s              | 2 min 27 s – 2 min 41 s (5 runs)                                  |
| Backend integration suite (302 tests) | 3 min 24 s, one process | 1 min 20 s – 1 min 23 s (3 runs, 4 workers + serial pass)         |
| Tier 1, one backend module change     | every integration test  | the files covering it and its importers (a leaf module: one file) |
| Maestro `profile`                     | 15 min 35 s¹            | 2 min 21 s                                                        |
| Maestro `safety`                      | 17 min 16 s¹            | 2 min 48 s                                                        |

¹ From the UI-refinement release gate (2026-12-21), on an emulator that had been running for a long time; the old flows could not be rerun on the same fresh emulator because the host had under 3 GB free (the preflight refused, and was not overridden). The new flows skip sign-up and onboarding through the screens, which accounted for most of each flow's device time.

Nothing was lost: test counts before and after are 559 → 578 backend (+3 revocation, +16 worker-guard tests), 386 mobile, 53 package and 25 → 31 script tests; backend coverage 96.38% → 96.92%. Four deliberate faults (a backend rule, a design-token colour, a mobile screen condition, a visibility permission) each made `make test-changed` fail, and were then restored.

The parallel `check` saves little on its own, because the backend coverage job waits for the test stack to start (about 25 s of the 50). The large savings come from never repeating an identical gate and from tier 1.

## Commands

```bash
make test-changed       # tier 1: only the checks your changes affect (DRY_RUN=1, BASE=origin/main, E2E=1)
make check              # tier 2: lint, format, types, every unit + integration suite with coverage gates, admin build
make gate               # tier 3: check + every end-to-end suite on one test stack
make release-gate       # release: gate with nothing reused

make test-unit          # backend unit, shared packages, mobile Jest, script tests: no services needed
make test-integration   # starts the test stack, resets it, backend integration + live API contract, stops it
make test-contract      # live API-client contract against the test API
make test-mobile        # mobile Jest + React Native Testing Library
make test-admin         # admin Playwright (shared admin build, starts the test stack)
make test-mobile-e2e    # Maestro on the emulator; FLOWS="a b", TAGS=…, E2E_CLEAN=1
make mobile-preflight   # device checks only (adb, emulator, dev build, memory)
make test               # test-unit + test-integration: full regression suite without a device
make test-e2e           # admin, then mobile end to end, on one test stack; always fresh
make coverage           # every unit + integration suite with coverage gates
make coverage-backend   # backend only (used by CI)
make admin-build        # admin production build, skipped when its inputs are unchanged

make test-env-up        # start the test stack and keep it running (debugging)
make test-env-down      # stop it and discard its data
make test-db-reset      # guarded reset of the TEST database and Redis
make openapi            # regenerate packages/api-client/openapi.json after an intended API change

FORCE=1 make check      # rerun a gate even if this exact tree already passed it
HELOYU_JOBS=1 make check  # no parallelism (debugging)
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
| `TEST_AUTH_PORT`       | 19999   | test GoTrue (`auth-test`)                     |
| `TEST_MAILPIT_PORT`    | 18025   | test Mailpit API (codes in emails)            |
| `TEST_SMTP_PORT`       | 11025   | test Mailpit SMTP                             |
| `TEST_OAUTH_MOCK_PORT` | 18080   | mock OIDC provider (`oauth-mock-test`)        |

## Fixtures and test data

- `client` (root conftest): HTTPX client on the in-process app (ASGI transport, no network).
- Integration (`tests/integration/conftest.py`): `test_settings` (session; fails with instructions if the stack is missing or not a test target), `engine`, `db_session` (inside a transaction that is always rolled back), `redis_client` + `key_prefix` (keys under a unique per-test prefix are deleted afterwards), `free_port` (a port with nothing listening, for failure tests). Cached engines and Redis clients are reset around each test.
- Deterministic data (`tests/support/seed.py`): `stable_uuid(name)` (UUIDv5), `seeded_random()`, `FIXED_NOW`, and a `SEEDERS` registry that business modules add to. There is no business data yet.
- Authentication (`tests/support/`): `mailpit.py` reads the codes the API emailed (only from the loopback test Mailpit); `oauth.py` runs a PKCE sign-in against the mock OIDC provider (`infrastructure/test/mock-oauth/server.py`, enabled in GoTrue as `keycloak`, refused by the API outside `ENVIRONMENT=test`). Integration tests use real GoTrue; `test_auth_failures.py` adds a scripted provider for outages and refusals that GoTrue can't be made to produce. Test addresses are `@example.com`.
- Maestro auth flows create a unique `maestro.<time>@example.com` account per run and read the code from the test Mailpit (`.maestro/scripts/mailpit-code.js`, loopback only).
- Staff (`apps/admin/e2e/support/staff.ts`): admin Playwright tests create staff with the real `heloyu.cli create-staff`, read the password code from the test Mailpit and compute TOTP codes (RFC 6238); fictional reports come from `services/api/tests/support/admin_e2e.py`. Both refuse anything but `ENVIRONMENT=test` and the local `*_test` database, which `make test-admin` provides.
- Evidence screenshots: Maestro `screenshots-*` flows (tag `screenshots`, excluded from normal runs: `make test-mobile-e2e FLOWS=screenshots-profile`) and the admin `e2e/screenshots.spec.ts` (skipped unless `ADMIN_SCREENSHOTS_DIR` is set). Both use test-stack data only and mask TOTP secrets.
- `journey.yaml` is the Phase 3 acceptance journey: invite, sign-up, onboarding, university verification, visibility, report and block, data copy, deletion.
- Mocking: FastAPI `dependency_overrides` for backend dependencies; `httpx.MockTransport` for outbound HTTP when integrations arrive; `jest.mock` for mobile modules (`@/lib/api`, native modules in `apps/mobile/jest.setup.ts`). Third-party services (AI, payments, push, email) are always mocked in automated tests. Mailpit can capture email in local integration tests.

## Coverage requirements

- Gates: **80%** lines/branches/functions for shared packages (Node) and mobile (Jest); **80%** combined line+branch for the backend (`[tool.coverage.report] fail_under`). CI enforces the same gates.
- Critical logic (authentication, matching, permissions, privacy, safety) needs every branch and denial path tested, well above the gate. `make coverage` enforces **≥ 90% lines and ≥ 90% branches** per critical area (`services/api/tests/support/critical_coverage.py`): authentication (`core/auth.py`, `modules/auth/`, `integrations/auth_provider/`) and accounts (`modules/accounts/`); later areas are added as they are built.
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
4. `make check` passes locally (a `REUSED` stamp for the identical tree counts), and `make test-e2e` passes fresh for user-facing changes. A milestone closes with `make gate`, and a release with `make release-gate`.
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
- **Maestro steps slow or "Heloyu isn't responding" (ANR) at cold start:** the emulator is short of memory. `scripts/mobile-e2e.sh` runs `adb shell am kill-all` before the flows to stop cached background apps. If it still happens, close other apps in the emulator or give the AVD more RAM if the host has it free. Check the Windows host too: the preflight refuses to start with under 3 GB available there, so close other apps or unused Docker stacks first.
- **ADB hangs (preflight: "adb did not answer"):** the Windows ADB server stopped responding, for example after `adb root`/`unroot` or after a Maestro run was killed mid-flow. End `adb.exe` in Task Manager (or `adb kill-server; adb start-server` in PowerShell), then rerun. Only end an adb.exe whose path is the Android SDK's `platform-tools`.
- **`docker` in WSL: "failed to connect … /var/run/docker.sock" while Docker Desktop runs:** Docker Desktop restarted (for example under memory pressure) without restoring its WSL integration. Restart Docker Desktop, or toggle Settings → Resources → WSL integration for Ubuntu.
- **Maestro scrolls stop on a sliver of the target or tap the wrong place:** Android clips accessibility bounds to the screen, so an element showing a few pixels counts as visible. Scroll until the next stable `testID` _below_ the target is visible, then `waitForAnimationToEnd`, then tap the target by id. Don't use `centerElement` (it reuses stale bounds) or fixed sleeps. Text shown through `BidiText` is wrapped in Unicode isolates, so match it with a regex such as `'\u2068?دبلن\u2069?'`.
- **Intermittent mobile Jest failures (seen during Phase 3.1, fixed):** a test rendered the app providers with a default TanStack `QueryClient`. Its garbage-collection timer outlived the test, which led to occasional "open handle" warnings and failures under coverage. Test query clients use `gcTime: Infinity` and `retry: false`. After the fix, 10 consecutive full `jest --coverage` runs passed (165/165 each) with no warnings. If failures come back, run the suite with `--detectOpenHandles` and look for timers or clients created outside a test's cleanup.
- **Maestro can't find the app:** run `make android` once to install the development build.
- **After Maestro the dev app shows the launcher:** it was last connected to the test Metro, which has stopped. Run `make mobile` and select the development server, or reopen the app.
- **Playwright browser missing:** `pnpm --filter @heloyu/admin exec playwright install chromium`.
- **Stale test stack after an interrupted run:** `make test-env-down`.
- **OpenAPI contract test fails:** the API changed. If intended, run `make openapi` and update `packages/api-client` to match.
