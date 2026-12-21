# Phase 3 final report: accounts and core safety

Date: 2026-12-21. Scope: Phase 3.2–3.9 of `Doc/requirements.md` §15 (3.1 was delivered in `b3fad89`). Detail lives in [phase-3-status.md](phase-3-status.md) (living status, acceptance criteria per milestone) and [traceability.md](traceability.md) (requirement → code → API → migration → tests → evidence). This report summarises; where it says "passed", the suite was executed.

## 1. Implementation

A real adult can register with e-mail (or Google), verify, pass the age check, onboard (V3 pp. 4–7), verify a university (p. 8), manage profile, visibility and settings (p. 27), block and report (p. 19 pattern), see and revoke consents, export their data and delete their account with a grace period. Staff sign in with mandatory TOTP and moderate through the admin app under the approved role matrix. Committed as `12cc868` (3.2) and `c4dffc4` (3.3–3.9).

## 2. Updated requirements

`Doc/requirements.md` carries per-requirement Phase 3 notes. Requirements whose full scope continues into later phases (e.g. ADM-02/03 match queues, ACC-08 identity, push delivery) stay partial and say what is missing.

## 3. Traceability

[traceability.md](traceability.md).

## 4. Status

All milestones 3.2–3.9 ✅ ([phase-3-status.md](phase-3-status.md)).

## 5. Decisions (ADRs)

| ADR                                                 | Decision                                                                                   |
| --------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| [0001](decisions/0001-auth-gotrue-bff.md)           | Self-hosted GoTrue behind the API (BFF), ES256 + JWKS, immediate revocation                |
| [0002](decisions/0002-language-catalogue.md)        | BCP 47 catalogue with dialect parents; no fixed language limit; waiting lists with consent |
| [0003](decisions/0003-campus-connect.md)            | Domain-matched universities, HMAC'd codes, hashed membership addresses, invite attribution |
| [0004](decisions/0004-profile-visibility.md)        | Matches/Close/Hidden visibility in one server policy; owner preview                        |
| [0005](decisions/0005-private-media.md)             | Photos re-encoded by the API, EXIF stripped, private storage, owner-only serving           |
| [0006](decisions/0006-safety-and-data-lifecycle.md) | Blocks, reports and cases without reporter exposure; restriction + appeal; export/deletion |
| [0007](decisions/0007-staff-administration.md)      | Separate staff population, mandatory TOTP, approved role matrix, server-side admin tokens  |

## 6. Migrations

`0001` accounts, consent, legal documents, audit · `0002` language catalogue and waiting lists · `0003` profiles and preferences · `0004` Campus Connect · `0005` visibility and settings · `0006` media objects · `0007` safety and privacy · `0008` staff and waiting-list notices. Each is covered by the up/down/up migration test and the models-match-migrations test; all were applied to the dev database additively.

## 7. API

93 operations on 81 paths in `packages/api-client/openapi.json`: 50 product paths under `/v1`, 29 staff paths under `/admin/v1`, plus health. One error envelope; every route declares a policy (tested). The typed client covers every route (contract test).

## 8. Security results

See the table in [phase-3-status.md](phase-3-status.md) (3.9, "Security results"): route policies, role matrix, IDOR, enumeration, rate limits, hidden-field leakage, uploads, MFA, sessions and development-only surfaces, all automated and executed. Not done: third-party penetration test, CI vulnerability scanning beyond lockfiles, production at-rest encryption review.

## 9. Tests and coverage (fresh release gate, 2026-12-21)

| Suite                                 | Result                                                               |
| ------------------------------------- | -------------------------------------------------------------------- |
| Backend unit + integration            | 559 passed; coverage 96.9%; critical groups ≥ 90% lines and branches |
| Mobile Jest + RNTL                    | 351 passed (31 suites)                                               |
| Shared packages, scripts, lint, types | passed                                                               |
| Admin Playwright                      | 20 passed                                                            |
| Maestro (Android emulator)            | 10/10 flows passed, including the full acceptance journey            |

Dev data was identical before and after (fingerprints in `~/heloyu-review/`).

## 10. Timings

`make release-gate` 55 min 25 s (check 5 min, admin end to end under 1 min, Maestro about 50 min across 10 flows). `make check` alone about 5–6 min.

## 11. Screenshots (EN/AR against V3)

`~/heloyu-review/phase-3.2/` (welcome, auth), `phase-3.4/` (onboarding), `phase-3.5/` (Campus), `phase-3.6/` (profile and settings), `phase-3.7/` (safety), `phase-3.8/` (admin, TOTP masked); V3 side-by-side comparisons in `phase-3.1/comparisons/`. All from fictional test accounts.

## 12. External integrations

GoTrue, Mailpit and SeaweedFS run for real in local containers. Google sign-in was verified manually with the real provider. Sign in with Apple is configuration only (no Apple account). Resend is adapter only (no verified domain). Automated tests use a mock OAuth provider and Mailpit.

## 13. Limitations

- Proposals pending legal review: deletion grace 14 days, exports 24 h, safety records and audit 12 months, draft legal texts. No compliance claim is made.
- Quiet-hour times are stored but not editable yet; notification preferences are stored only (no push).
- Admin isn't deployed; production needs network restriction, HTTPS and preferably SSO or passkeys.
- Google OAuth is in Testing mode (listed test users only).
- E-mail links use `heloyu://`; code entry is the reliable path until HTTPS App Links exist.
- GitHub CI had been failing since the 3.1 commit (missing setup-uv tag, uv not installed in the e2e job, compose job missing auth keys); fixed in `.github/workflows/ci.yml` with the commit after this report.

## 14. Running it

`make up` (dev stack), `make mobile` (Android development build), `make admin` (admin on localhost). Staff: `python -m heloyu.cli create-staff` in `services/api`. Full detail in [setup.md](setup.md) and [testing.md](testing.md).

## 15. Git change summary

From `b3fad89` to `c4dffc4`: 377 files, +47,715 / −339 lines. Backend source 81 files, backend tests 51, mobile source 129, Maestro flows 27, admin 31, shared packages 17 (mostly the generated OpenAPI document and typed client), docs 14. Secret scan of the change set: no credentials, environment files with values, or personal data.

## 16. Phase 4 recommendations

1. Relationships first: introductions and partnerships feed the existing `RelationshipProvider`, so Matches/Close visibility starts working without changing the policy.
2. Matching uses the stored preferences (comfort, availability, scope, Campus membership, home country) and `is_blocked`; keep self-declared home country separate from verified institutional country.
3. Push delivery behind the existing notification preferences and quiet hours.
4. Before any production deployment: legal review of retention and texts, penetration test, dependency scanning in CI, HTTPS App Links, admin network restriction.
