# Phase 3 status (living document)

Updated as each slice lands. Plan: `~/.claude/plans/…phase-eager-whistle…md` (approved 2026-12-19).
Scope: Phase 3.2–3.9 of `Doc/requirements.md` §15. Phase 3.1 (design system) is complete (commit `b3fad89`).

Legend: ✅ done and tested · 🟡 partial (see notes) · ⏳ not started · ⛔ blocked (needs a decision or credentials)

## Milestones

| Milestone                            | Status                                  | Requirements                                   | Notes               |
| ------------------------------------ | --------------------------------------- | ---------------------------------------------- | ------------------- |
| 3.1 Design system                    | ✅                                      | UX-02, UX-03, UX-05–07, NFR-05                 | Committed `b3fad89` |
| 3.2 Auth and account lifecycle       | ✅ (Google real-provider check pending) | ACC-01, ACC-02, ARC-07, SAF-04, SAF-07, SAF-10 | ADR 0001            |
| 3.3 Language catalogue               | ⏳                                      | LAN-01–04, ACC-03                              |                     |
| 3.4 Onboarding and preferences       | ⏳                                      | ACC-03–06, ACC-09                              |                     |
| 3.5 Campus Connect                   | ⏳                                      | ACC-07, LAN-05, SAF-05, ADM-02                 |                     |
| 3.6 Profile, settings and privacy    | ⏳                                      | ACC-10–12, SAF-06, ARC-06, DATA-01, DATA-04    |                     |
| 3.7 Safety and consent               | ⏳                                      | SAF-01–04, SAF-07, SAF-08, DATA-03, ARC-08     |                     |
| 3.8 Administration                   | ⏳                                      | ADM-01–03                                      |                     |
| 3.9 Final integration and acceptance | ⏳                                      | REL-01, REL-06/07 (part)                       |                     |

## 3.2 Authentication and account lifecycle

### Acceptance criteria

1. An adult registers with email, password and date of birth, accepting the current terms and privacy notice. They verify with a 6-digit code e-mailed in their language, then sign in and out. ✅ (integration tests; Maestro `auth-email`, `auth-arabic` on the emulator)
2. The server refuses an under-18, future or implausible date of birth, an unaccepted or outdated legal version, or a weak password **before** any auth account exists. ✅
3. Responses never reveal whether an e-mail is registered:
   - registration and recovery always answer 202 after ≥0.6 s;
   - wrong password and unknown e-mail give the same 401.

   ✅

4. Verification and password reset must come from the device that asked (device binding), which defeats pre-registration takeover. After 5 wrong codes the code expires. ✅
5. Brute force is throttled (Redis limits per e-mail, e-mail+IP and IP) with `Retry-After`. ✅
6. Refresh tokens rotate. Reusing an old one ends the whole session family. ✅
7. Sign-out revokes the access token immediately (Redis denylist); "everywhere" revokes all sessions; a password reset revokes all other sessions. ✅
8. Restricted accounts lose access immediately; deleted accounts are signed out. ✅
9. External sign-in (PKCE) works against the mock provider:
   - new accounts must confirm eligibility, and under-18s are removed at once with no date of birth kept;
   - a verified e-mail links to the existing account;
   - an unverified e-mail cannot take over an account;
   - codes are single-use and need the right verifier.

   ✅

10. Heloyu stores no passwords or password hashes; GoTrue holds the credentials. ✅ (schema test)
11. Logs never contain e-mails, tokens, passwords or dates of birth (redaction filter). ✅ (unit tests)
12. Mobile: V3 p. 3 welcome; email sign-up, code, sign-in, reset and eligibility screens in EN/AR; Google and Apple buttons appear only when the API lists them (`GET /v1/auth/options`). ✅ (RNTL; Maestro EN and AR; screenshots `~/heloyu-review/phase-3.2/`)
13. Session storage: the refresh token only in the platform keystore, the access token only in memory; concurrent refreshes share one request; being offline at launch keeps the session and offers a retry. ✅ (unit tests)

### Endpoints (all `/v1`)

| Method and path                        | Purpose                                                                                  |
| -------------------------------------- | ---------------------------------------------------------------------------------------- |
| `POST /auth/register`                  | Start registration (202 always)                                                          |
| `POST /auth/verify`                    | Code plus device binding gives a session; creates the account (`onboarding`)             |
| `POST /auth/sign-in`                   | Password sign-in                                                                         |
| `POST /auth/refresh`                   | Rotate the refresh token                                                                 |
| `POST /auth/sign-out`                  | Local or `everywhere`                                                                    |
| `POST /auth/password/forgot`           | 202 always                                                                               |
| `POST /auth/password/reset`            | Code, device binding and new password; ends other sessions                               |
| `GET /auth/oauth/{provider}/authorize` | PKCE authorize URL (`google` and `apple` when configured; `keycloak` mock in tests only) |
| `POST /auth/oauth/exchange`            | Callback code plus verifier gives a session                                              |
| `GET /me`, `PATCH /me`                 | Account summary; app language                                                            |
| `POST /me/eligibility`                 | Date of birth and consent for external-sign-in accounts                                  |
| `GET /auth/options`                    | Public: offered sign-in providers (names only), minimum age, password length             |
| `GET /legal/{kind}?locale=`            | Current terms, privacy notice or community rules (drafts)                                |

### Migrations

- `0001`:
  - tables `users`, `consent_records`, `legal_documents` and `audit_events`;
  - seeds DRAFT legal texts (EN/AR, `draft-2026-12`, marked "pending legal review").

  Upgrade, downgrade and re-upgrade verified.

### Infrastructure

- GoTrue `v2.200.0` in dev (`auth`, port 9999) and test (`auth-test`, 19999). Its database `heloyu_auth` is created idempotently by `auth-db-init`.
- Test stack additions:
  - `mailpit-test` (18025 API, 11025 SMTP);
  - `oauth-mock-test` (18080, standard-library mock provider).
- Keys:
  - `make auth-keys` generates local keys into `.env`;
  - the test stack generates throwaway keys into `.cache/test-auth.env`.

  All are git-ignored.

- Google: the user runs `scripts/import-google-oauth.sh`; Claude never reads the credentials.
- Coverage gate: `tests/support/critical_coverage.py` requires ≥90% lines and branches for authentication and accounts (part of `make coverage`).

### Mobile

- `src/features/auth`: session store (`expo-secure-store`, single-flight refresh), device binding, PKCE (`expo-crypto`, `expo-web-browser`), validation mirroring the API (Arabic-Indic digits accepted), translated error mapping, screens.
- Routes: entry gate `src/app/index.tsx` → `(auth)` welcome, sign-up, verify, sign-in, forgot, reset → `(app)` eligibility, home (placeholder until 3.4). The Phase 2 foundation screen moved to the development-only `(dev)/foundation` route.
- Strings: `packages/localization/src/auth.ts` (EN/AR).
- Welcome hero is built from type (greeting bubbles), not an image; final V3 artwork can replace it.
- Without Google configured, the welcome screen shows Email as the main (ink) button; V3 shows Apple in ink and Google/Email as a pair. That arrangement appears automatically once providers are configured.

### Tests (latest run, 2026-12-19, all executed)

- **Milestone gate `make gate` (tier 3, fresh): passed in 10 min 43 s** on the final 3.2 tree: `make check` (183 backend, 235 mobile, packages, lint, types, coverage gates), admin Playwright 11 passed, Maestro 5/5 flows (foundation, auth-arabic, auth-email, design-system, language-switch) in 8 min 55 s. Dev-data fingerprint identical before and after (`dev-fingerprint-3.2-before-gate.txt` / `-after-gate.txt`).

- `make check` (tier 2, fresh): passed in 1 min 9 s.
  - Backend: 183 tests, total coverage 99.09%; authentication lines 99.7% / branches 98.0%; accounts 99.5% / 95.0%.
  - Mobile Jest: 234 tests (auth feature 100% lines/branches in logic files).
  - Packages: api-client 15 unit + 3 live (register → code from Mailpit → me → sign-out), design-tokens 14, localization 6; scripts 24.
- Maestro on the Android emulator (test stack): `auth-email` ✅, `auth-arabic` ✅, `foundation` ✅, `language-switch` ✅, `design-system` ✅, plus `screenshots-auth` (evidence only).
- Fixes found by testing: `make check` ran the live contract in parallel with the backend suite, whose test-DB reset raced it (now sequential); TanStack mutation timers kept Jest alive (tests set `gcTime`); the number pad covered the date fields in the scrolled Arabic form (flow closes the keyboard).

## External integrations

| Integration                        | Status                                                                                                        |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| Supabase Auth (GoTrue) self-hosted | **Real**, local containers (dev and test)                                                                     |
| Mailpit (dev and test e-mail)      | **Real**, local                                                                                               |
| Google sign-in                     | **Configuration ready**; real-provider check pending the user's `import-google-oauth.sh` run and redirect URI |
| Sign in with Apple                 | **Configuration only**: no Apple Developer account                                                            |
| Resend                             | **Adapter only** (unit-tested with a mock transport); inactive, no verified domain                            |
| External OAuth in automated tests  | **Mock provider** (`keycloak` path in GoTrue)                                                                 |

## Decisions

- [ADR 0001](decisions/0001-auth-gotrue-bff.md): GoTrue behind the API (BFF), ES256 with JWKS, Heloyu-sent e-mail, device-bound codes, revocation model.

## Proposals pending legal review (configurable)

- Deletion grace 14 days; export links 24 h; safety records pseudonymised and kept 12 months after closure; audit events 12 months.
- Draft legal texts (`draft-2026-12`) are placeholders, not legal documents.
- Session inactivity timeout of 30 days (`GOTRUE_SESSIONS_INACTIVITY_TIMEOUT=720h`).

## Limitations and blockers

- Emulator reliability: the Windows ADB server hung once and the emulator degraded after hours of uptime (system_server/interrupt load, "package is frozen" on clear-data). Recovered by restarting adb, dropping WSL caches (user) and a plain emulator reboot (user-approved). Not an app defect.
- Real Google sign-in not yet verified: waiting for the user to run `scripts/import-google-oauth.sh` and confirm the redirect URI.
- E-mail links use the `heloyu://` scheme; e-mail apps may not open custom schemes, so the app uses code entry. HTTPS App Links need a production domain.
- Auth rate limits are per process window (Redis fixed window), not adaptive.

## Dev-data fingerprints

- Baseline after migration 0001 and the GoTrue database: `~/heloyu-review/dev-fingerprint-3.2-baseline.txt`.
- Around `make check`: before/after identical except dev Redis db2 (Celery results, written by the dev worker itself) 11 → 12 keys; tests use a separate Redis.
- Around the Maestro runs: `dev-fingerprint-3.2-before-e2e.txt` and `-after-e2e.txt` identical.
