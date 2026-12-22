# Phase 4 status (living document)

Updated after every slice. Brief: [phase-4-brief.md](phase-4-brief.md) (2026-12-22). Branch `phase-4` from `origin/main` at `5e27035`.
Scope: Phase 4 of `Doc/requirements.md` v1.1 §15.2 (slices 4.1–4.7), plus 4.0 (faster tests) and 4.8 (local test people).

**Resuming after an interruption:** reread the brief and this file, then continue from the first slice that is not ✅.

Legend: ✅ done and tested · 🟡 partial (see notes) · ⏳ not started · ⛔ blocked (needs a decision or credentials)

## Milestones

| Slice                          | Status | Requirements                           | Notes              |
| ------------------------------ | ------ | -------------------------------------- | ------------------ |
| Setup and baseline             | 🟡     | —                                      |                    |
| 4.0 Faster tests               | ✅     | TST-*                                  |                    |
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

Commits `b4138ef` (code) and the docs commit after it. Details and timings in [testing.md](testing.md#measured-timings).

1. ✅ Flows are read from `.maestro/`. Every feature folder, route and subflow is mapped (`FEATURE_FLOWS`, `ROUTE_FLOWS`, a scan of subflow and script use). A script test fails on any unmapped flow, feature or module (`scripts/affected.test.mts`, 31 tests).
2. ✅ Backend integration tests are selected by `pytest.mark.covers` plus importers. Shared code still runs everything.
3. ✅ `jest --findRelatedTests` found no mobile tests for a package file (it doesn't follow workspace imports), so packages keep the whole mobile suite.
4. ✅ Unclassified paths still fall back to `make check` (existing tests kept).
5. ✅ `profile` and `safety` start from a ready account made through the real test API (`scripts/ready-account.js`, loopback only), with every assertion kept. Both passed on the emulator: `profile` 2 min 21 s, `safety` 2 min 48 s.
6. ✅ pytest-xdist kept, after 3 integration-only runs and 3 `make check` runs in a row passed. It gives 4 workers with their own `*_test` database and Redis database (guards unit-tested).
   - One test turned out load-sensitive: refresh-token reuse, a GoTrue cleanup effect. It now runs in the serial pass; the reason is in the test.
7. ✅ Times, counts and coverage recorded:
   - `make check` 5 min 23 s → 2 min 27–41 s;
   - integration 3 min 24 s → 1 min 20 s;
   - backend tests 559 → 578, coverage 96.38% → 96.92%.
   - Four deliberate faults each failed `make test-changed`. The first mobile fault picked turned out to be a no-op (React Native swaps left/right in Arabic), so a real one was used.

**Not done:** rerunning the old flows on the same fresh emulator for a fair "before" time, because the host had under 3 GB free and the preflight refused. The "before" times are therefore from the 2026-12-21 release gate.

_Further slices' criteria are added when each slice starts._
