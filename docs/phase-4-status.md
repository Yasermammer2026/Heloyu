# Phase 4 status (living document)

Updated after every slice. Brief: [phase-4-brief.md](phase-4-brief.md) (2026-12-22). Branch `phase-4` from `origin/main` at `5e27035`.
Scope: Phase 4 of `Doc/requirements.md` v1.1 §15.2 (slices 4.1–4.7), plus 4.0 (faster tests) and 4.8 (local test people).

**Resuming after an interruption:** reread the brief and this file, then continue from the first slice that is not ✅.

Legend: ✅ done and tested · 🟡 partial (see notes) · ⏳ not started · ⛔ blocked (needs a decision or credentials)

## Milestones

| Slice                          | Status | Requirements                           | Notes                          |
| ------------------------------ | ------ | -------------------------------------- | ------------------------------ |
| Setup and baseline             | 🟡     | —                                      |                                |
| 4.0 Faster tests               | ✅     | TST-*                                  |                                |
| UI foundation (§5.7 steps 1–2) | ✅     | UX-*                                   | gallery grows with each screen |
| 4.1 Questions about you        | 🟡     | ACC-13, ACC-14, ACC-10 (part)          |                                |
| 4.2 Optional AI profile        | ⏳     | MAT-12, MAT-13, AI-S02–S10 (part)      |                                |
| 4.3 Matching engine            | ⏳     | MAT-04–06, MAT-13, MAT-14              |                                |
| 4.4 Partner introductions      | ⏳     | MAT-01, MAT-02, MAT-07–10              |                                |
| 4.5 Circles                    | ⏳     | MAT-03, MAT-15, CIR-02, CIR-04, CIR-05 |                                |
| 4.6 Rooms                      | ⏳     | CIR-01–05, ACC-10, SAF-02              |                                |
| 4.8 Test people (local only)   | ⏳     | —                                      | built with 4.4–4.6             |
| 4.7 Quality and release gate   | ⏳     | REL-_, TST-_                           |                                |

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

**Found later (2026-12-22):** the test OAuth provider holds one "next identity" slot, so parallel workers could take each other's identity (3 failures in one `make check`). Each sign-in now holds a host-wide file lock from queuing to hand-out (`tests/support/oauth.py`, regression test `tests/unit/test_oauth_support.py`). Commit `e255869`.

### UI foundation (§5.7 steps 1–2)

Commit `d6005c9`.

1. ✅ Bricolage Grotesque 800 for Latin `display`, `title`, `headline`; Figtree and IBM Plex Sans Arabic unchanged. It is a JS-and-font package loaded by the existing expo-font, so no native change (`app.json` untouched). Tests: `theme.test.ts`, `text.test.tsx`, `hooks.test.tsx`.
2. ✅ New `@/ui` components with tests (`src/ui/__tests__/people.test.tsx`, 19): PersonBubble and TestLabel, HelloBubble, ChoicePair, PairHero, WaitingRings, CircleSeats, FloatingNavBar. They cover names for screen readers, the Arabic layout, reduced motion, 48 dp targets, a badge only for a real count, and stacking with large text.
3. ✅ Animations that start on their own wait for the OS reduce-motion answer (`useMotionAllowed`, `useReduceMotionSetting`). The old hook answered "motion is fine" on the first frame, so an entrance could start for someone who had asked for less motion.
4. ✅ Tokens: peach tone, person-tone order, `navInactive`; contrast pairs for the ink bar and every person tone, all ≥ 4.5:1.
5. ✅ Showcase section "Introductions and circles" (EN/AR) with a test.
6. 🟡 The dev state gallery is built screen by screen as each Phase 4 screen arrives.

`make check` passed fresh: 2 min 36 s; backend 577, mobile 408; coverage 96.96%.

### 4.1 Questions about you (ACC-13, ACC-14; brief §2.1, §2.2, §2.9, §5.8)

**Decisions (code over brief where they differ):**

- Six questions, in a fixed, versioned catalogue (`modules/questions/catalogue.py`):
  - `about_you`: free text, describe yourself and how you like to talk;
  - `talk_style`: listener / balanced / talker;
  - `enjoy_talking`: free text, with the person's interest chips offered as examples;
  - `partner_qualities`: free text;
  - `motivation`: up to 3 of a fixed list;
  - `frequency`: weekly / a few times a week / daily, stored in the existing `preferences.frequency` (already editable in settings), so it is never asked twice.
- Reused, not asked again: languages and level, interests, modes, formats, availability, comfort and "Why this language?".
- Onboarding's server steps (`languages → you → rhythm → promise`) are unchanged, so the installed preview app never meets an unknown step. New clients ask the questions between rhythm and the promise. "Ready for matching" is computed separately, and no account changes status.

**Criteria:**

1. ⏳ `GET /v1/me/questions` returns the catalogue version, each question's kind, choices and limits, the person's answers with their revision numbers, and `ready_for_matching`. Only the owner can read it; there is no staff route.
2. ⏳ `PUT /v1/me/questions/{code}` saves one answer: answered, `not_sure` (one tap, no text needed) or draft (partial text, never counts). Text is tidied with the profile rules: hidden characters refused, limit 280. Choices must be known, at most 3 for motivation.
3. ⏳ Revisions: a write names the revision it read. A mismatch, including two devices answering the first time at once, returns 409 `answer_changed`, and nothing is overwritten (proved on separate connections).
4. ⏳ `DELETE /v1/me/questions/{code}` removes an answer, given the same revision check. The person is then not ready.
5. ⏳ `ready_for_matching` needs completed onboarding plus every question answered or "Not sure yet". Drafts don't count. An existing account keeps its status and everything else.
6. ⏳ Privacy:
   - answers are in the privacy inventory, exported and deleted with the account;
   - never in logs, including validation errors (a marker-text search over captured logs);
   - every route has a policy; the new module is in `critical_coverage.py`.
7. ⏳ Gender (§2.1):
   - the optional question is offered to everyone, with the line "Only used so people can choose who they feel comfortable with. Never shown.";
   - choosing "Anyone" no longer clears it;
   - the rule "someone who doesn't answer isn't matched with people who chose Women or Men" is stated in the app (enforced in 4.3).
8. ⏳ Photo tier (§2.2): `photo` is a visibility line, Hidden by default, so existing photos stay Hidden. A new upload asks who sees it.
9. ⏳ Mobile:
   - the questions flow follows brief §5.3.1 (one question at a time, three example answers, "Not sure yet", saved quietly, offline keeps the text, "Welcome back" on resume);
   - the onboarding step for new accounts;
   - a settings route "How we match you" to see, edit and remove answers ("Only you see this.");
   - EN and AR.
10. ⏳ §5.8:
    - quiet hours editable as an hour list in a sheet;
    - dialect names never cut off.
11. ⏳ Tests:
    - backend unit and integration, plus the API contract and client;
    - mobile Jest;
    - Maestro `questions` (resume a draft; an existing account completes the questions);
    - updated onboarding flows.

_Further slices' criteria are added when each slice starts._
