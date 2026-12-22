# Phase 4 status (living document)

Updated after every slice. Brief: [phase-4-brief.md](phase-4-brief.md) (2026-12-22). Branch `phase-4` from `origin/main` at `5e27035`.
Scope: Phase 4 of `Doc/requirements.md` v1.1 §15.2 (slices 4.1–4.7), plus 4.0 (faster tests) and 4.8 (local test people).

**Resuming after an interruption:** reread the brief and this file, then continue from the first slice that is not ✅.

Legend: ✅ done and tested · 🟡 partial (see notes) · ⏳ not started · ⛔ blocked (needs a decision or credentials)

## Milestones

| Slice                          | Status | Requirements                           | Notes              |
| ------------------------------ | ------ | -------------------------------------- | ------------------ |
| Setup and baseline             | 🟡     | —                                      |                    |
| 4.0 Faster tests               | ⏳     | TST-*                                  |                    |
| UI foundation (§5.7 steps 1–2) | ⏳     | UX-*                                   |                    |
| 4.1 Questions about you        | ⏳     | ACC-13, ACC-14, ACC-10 (part)          |                    |
| 4.2 Optional AI profile        | ⏳     | MAT-12, MAT-13, AI-S02–S10 (part)      |                    |
| 4.3 Matching engine            | ⏳     | MAT-04–06, MAT-13, MAT-14              |                    |
| 4.4 Partner introductions      | ⏳     | MAT-01, MAT-02, MAT-07–10              |                    |
| 4.5 Circles                    | ⏳     | MAT-03, MAT-15, CIR-02, CIR-04, CIR-05 |                    |
| 4.6 Rooms                      | ⏳     | CIR-01–05, ACC-10, SAF-02              |                    |
| 4.8 Test people (local only)   | ⏳     | —                                      | built with 4.4–4.6 |
| 4.7 Quality and release gate   | ⏳     | REL-_, TST-_                           |                    |

## Baseline (before any Phase 4 change)

`FORCE=1 make check` on `5e27035` plus the brief, 2026-12-22: **5 min 23 s, failed**:

- **Formatting:** the new brief was not Prettier-formatted (fixed: formatted, wording unchanged).
- **Two pre-existing flaky backend tests** failed under the parallel load of `make check` and passed alone (4 of 4 runs):
  - `test_registering_a_confirmed_email_looks_identical_and_warns_the_owner` assumed Mailpit lists the warning before the code e-mail. Both arrive within moments, so it now checks the set of subjects, the same fix as the waiting-list test in `9a2674c`.
  - `test_administrators_add_change_disable_and_reset_staff`: a token issued a second before a role change still worked. Tokens carry the auth server's `iat`, compared with the API's clock, so an auth clock slightly ahead escapes the cut-off.
    - Fix: `revoke_all_sessions` now covers a 2 s skew margin (`auth_revocation_skew_seconds`, 1–30). Sessions started through the API afterwards stay valid through the existing exemption list.
    - Regression tests: `tests/integration/test_revocation.py` (3).
    - Not proven as the cause: the clocks agreed within 0.15 s when measured. The margin is a sound hardening regardless; if the test fails again, look elsewhere.

**Counts and coverage at baseline:**

| Suite                        | Tests                                           | Coverage                           |
| ---------------------------- | ----------------------------------------------- | ---------------------------------- |
| Backend (unit + integration) | 559 (557 passed, the 2 flaky above failed)      | 96.38% lines+branches              |
| Mobile Jest                  | 386 in 37 suites                                | 93.93% statements, 91.98% branches |
| Packages                     | design-tokens 17, localization 6, api-client 30 | 100 / 100 / 100% lines             |
| Scripts                      | 25                                              | 100% lines                         |

**Timings:**

- Tier 1 after the fix: `make test-changed` 3 min 36 s. Backend integration alone took 3 min 24 s (302 tests), because any backend change runs all of them; slice 4.0 targets this.
- Phase 3 release gate (from `phase-3-report.md`): 55 min 25 s, with Maestro about 50 min across 10 flows.

## Findings from brief §2, checked against `5e27035`

All 15 confirmed in the code before any change (2026-12-22):

| #   | Finding                                   | Evidence                                                                      |
| --- | ----------------------------------------- | ----------------------------------------------------------------------------- |
| 1   | Gender saved only when comfort ≠ anyone   | `rhythm-screen.tsx:121`                                                       |
| 2   | No photo visibility tier                  | `profiles/visibility.py:25` `FIELDS` has no `photo`                           |
| 3   | Visibility not connected to relationships | `NoRelationshipsYet` (`visibility.py:51`); `is_blocked` has no callers        |
| 4   | Block changes nothing else                | `safety/service.py:62` only inserts a row                                     |
| 5   | Dialects break exact matching             | `languages.parent_id` exists, unused by any match logic (none exists)         |
| 6   | No worker in the test stack               | `compose.test.yaml` services: postgres, redis, api, auth, mailpit, oauth mock |
| 7   | Async clients in Celery                   | only `privacy/tasks.py` uses tasks; pattern to follow                         |
| 8   | Lost jobs                                 | no outbox yet; to build                                                       |
| 9   | Onboarding redirect                       | `(app)/_layout.tsx:43`                                                        |
| 10  | Rooms with no messages                    | no rooms yet                                                                  |
| 11  | Nobody notices an introduction            | no notification path yet                                                      |
| 12  | V3 shows features that don't exist        | V3 pp. 10, 12–14                                                              |
| 13  | OTA runtime follows app version           | `app.json` `runtimeVersion.policy = appVersion`                               |
| 14  | Inventory, policies, coverage, env        | `privacy/inventory.py`, `test_route_policies.py`, `critical_coverage.py`      |
| 15  | Stale docs                                | README "Phase 2"; `docs/architecture.md`                                      |

## Acceptance criteria per slice

Each slice lists its criteria here before code; each criterion gets ✅ and its evidence when proven.

### 4.0 Faster tests

1. `scripts/affected.mts` reads the Maestro flows from `.maestro/` (not `screenshots-*`), and maps every mobile feature folder, route group and subflow to the flows that use them. A script test fails if a flow or a feature folder has no mapping.
2. A backend source change runs only the integration tests of its module and of the modules that import it. `core/`, `infrastructure/`, `models.py`, migrations, `conftest.py` and `tests/support` still run all of them.
3. Shared package changes use `jest --findRelatedTests` only if it is proven to follow the workspace imports; otherwise the whole mobile suite still runs.
4. Unclassified paths still fall back to `make check`.
5. `profile` and `safety` Maestro flows start from a ready account created through a test-only API helper (refused outside the local test stack) and keep every assertion.
6. pytest-xdist is kept only if it is faster and three full runs in a row pass; otherwise it is reverted and the reason recorded.
7. Before/after times, test counts and coverage recorded; four deliberate faults (backend, shared package, mobile feature, permission check) each fail `make test-changed`.

_Further slices' criteria are added when each slice starts._
