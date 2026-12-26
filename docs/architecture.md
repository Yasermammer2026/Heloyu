# Architecture

## Repository

```
apps/mobile          Expo (React Native) app: the product
apps/admin           Next.js dashboard for staff
packages/            TypeScript shared by both apps (platform-neutral source, no build step)
  api-client         typed HTTP client + Zod response validation
  design-tokens      Design V3 colours, type, spacing
  localization       en/ar resources, language and direction helpers (i18next)
services/api         Python backend: FastAPI API + Celery worker/beat, one codebase
services/worker      README only: the worker runs from services/api
infrastructure/      Dockerfile(s) for the backend image
content/             editorial content (reading library, prompts), later
docs/                this documentation
Doc/                 design PDFs (V3 is official)
```

JavaScript workspaces are managed by **pnpm** (`pnpm-workspace.yaml`, one `pnpm-lock.yaml`). Python is managed by **uv** (`services/api/uv.lock`).

## Runtime view (local development)

```
 Android emulator (Windows)                 Browser
   Heloyu dev build ──adb reverse──┐          │
   Metro (WSL :8081) ◄─────────────┤          ▼
                                   │    Next.js admin (WSL :3001) ── server-side ──┐
                                   ▼                                               ▼
                      ┌──────────────────────── Docker (heloyu_default network) ──────────────┐
                      │  api (FastAPI, :8000) ──► postgres 17   redis 7 ◄── worker (Celery)     │
                      │                                          ▲      ◄── beat   (Celery)     │
                      │  s3 (SeaweedFS, :8333, auth required)    mailpit (SMTP :1025, UI :8025) │
                      │  auth (GoTrue v2.200, :9999) ──► postgres (separate heloyu_auth database)│
                      └────────────────────────────────────────────────────────────────────────┘
```

Every published port is bound to `127.0.0.1`. Containers talk over the internal compose network by service name.

## Backend: modular monolith

One deployable Python package, `heloyu`, with strict internal boundaries:

- **`core/`**: settings and logging. No business logic.
- **`infrastructure/`**: adapters to PostgreSQL (SQLAlchemy 2 async), Redis and Celery. Only infrastructure code knows connection details.
- **`modules/<name>/`**: one folder per business capability (planned: users, matching, circles, chat, learning, safety). A module owns its `router.py`, `schemas.py`, `service.py`, `models.py` and `tasks.py`. Other modules call its service functions and never touch its tables directly. Modules now: `health`, `auth`, `accounts`, `audit`, `languages`, `universities`, `profiles`, `media`, `safety`, `privacy`, `staff`, `admin` (Phases 1–3), and `questions`, `enrichment`, `switches`, `matching`, `introductions` (partners and circles), `rooms` and `test_people` (Phase 4).
- **`integrations/`**: third-party clients (OpenAI, LiveKit, email, storage), each behind an interface owned by the module that uses it. Paid services are deferred.

The API (`heloyu.main:app`), the Celery worker and Celery Beat (`heloyu.worker`) all run from the same image, so tasks and endpoints share models and services without duplication.

**Database:** models register on `heloyu.infrastructure.db.Base`, which has a deterministic constraint naming convention. Alembic (`services/api/migrations`, async template) reads `DATABASE_URL` from settings. Migrations 0001–0013; Phase 4 added 0009–0013, all additive.

**Authentication (Phase 3.2):** [ADR 0001](decisions/0001-auth-gotrue-bff.md). The apps call `/v1/auth/*` on the API, which calls GoTrue's REST and admin API (`integrations/auth_provider/`). The API verifies GoTrue's ES256 access tokens against its JWKS (`core/auth.py`), checks a Redis session denylist for immediate revocation, and gates routes by account status (`AnyAccount`, `EligibleAccount`, `ActiveAccount`). Accounts, eligibility (date of birth, 18+), versioned legal documents, consents and audit events live in Heloyu's database (`modules/accounts`, `modules/audit`). Heloyu sends its own emails (verification codes bound to the device that asked for them), and enforces its own Redis rate limits. Every error uses one envelope: `{"error": {"code", "message", "fields", "request_id"}}`.

**Matching and rooms (Phase 4):** [ADR 0009](decisions/0009-ai-profile-enrichment.md)–[0013](decisions/0013-navigation-and-people-screens.md). The engine (`modules/matching/engine/`) is pure functions: two-way hard filters, then versioned weights, with deterministic tie-breaks. `modules/matching/service.py` loads people from PostgreSQL and `cache.py` keeps ranked ids and scores in Redis for two minutes. Every offer, final yes and room creation rechecks the hard filters in PostgreSQL under row locks taken in a fixed order. Celery tasks: `introductions.match` (expire, then a pass, every minute and right after someone starts waiting), `introductions.notify` (the content-free e-mail after quiet hours), and the AI profile jobs (`enrichment`, fake provider unless configured). Matching makes no AI calls. `MATCHING_ENABLED` and the staff pause switches stop asking and offering.

**Health:** `GET /health` is liveness (no dependencies); `GET /health/ready` checks PostgreSQL and Redis and returns 503 if either fails.

## Mobile

- **Expo SDK 58, Expo Router,** TypeScript strict, development builds (`expo-dev-client`). Native projects are generated by prebuild (Continuous Native Generation) and are not committed.
- **Folders:** `src/app` (routes, kept thin), `src/providers` (TanStack Query, i18n, gesture root), `src/lib` (env, API client), and `src/features/<name>` as features arrive (see `src/features/README.md`).
- **State:** server state in TanStack Query, client state in Zustand, forms with React Hook Form + Zod.
- **Session:** `src/features/auth`: the refresh token is kept only in the platform keystore (`expo-secure-store`), the access token only in memory; the API client refreshes once on `token_expired` (single-flight, so a rotated token is never reused). The entry route (`src/app/index.tsx`) routes by session and account status to `(auth)` (welcome, sign-up, code, sign-in, reset) or `(app)`: eligibility and onboarding, then the signed-in places under `(app)/(places)` (People, Talk, Explore, behind a floating bar) with finding, introduction, hello and room screens on top ([ADR 0013](decisions/0013-navigation-and-people-screens.md)). OAuth uses PKCE in the system browser (`expo-web-browser`) and returns to `heloyu://auth/callback`.
- **Language and direction:** the stored choice, else the device language (expo-localization). Arabic switches React Native's `I18nManager` to RTL and reloads, so the whole layout mirrors, as Design V3 requires.

## Admin

Next.js 16 App Router with Cache Components. All routes live under `app/[lang]`, where the root layout sets `<html lang dir>`. `proxy.ts` sends `/` to the visitor's preferred supported language. Data is fetched in server components; the API URL is server-only.

## Shared packages

Plain TypeScript with no React Native or DOM imports, exported as source (`exports: ./src/index.ts`). Metro consumes them natively; Next.js through `transpilePackages`. Each has unit tests run with Node's built-in test runner.
