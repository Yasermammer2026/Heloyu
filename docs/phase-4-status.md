# Phase 4 status (living document)

Updated after every slice. Brief: [phase-4-brief.md](phase-4-brief.md) (2026-12-22). Branch `phase-4` from `origin/main` at `5e27035`.
Historical scope: Phase 4 of `Doc/requirements.md` **v1.2** (23 December 2026) §15.2 (slices 4.1–4.7), plus 4.0 (faster tests) and 4.8 (local test people).
v1.2 adds two requirements to 4.6: **CIR-09** (shared context in rooms) and **CIR-10** (partner break). Everything else in v1.2 is Phase 5/6 or later and is not built here.

**Resuming after an interruption:** reread the brief and this file, then continue from the first slice that is not ✅.

Legend: ✅ done and tested · 🟡 partial (see notes) · ⏳ not started · ⛔ blocked (needs a decision or credentials)

## Milestones

| Slice                          | Status | Requirements                           | Notes                                     |
| ------------------------------ | ------ | -------------------------------------- | ----------------------------------------- |
| Setup and baseline             | 🟡     | —                                      |                                           |
| 4.0 Faster tests               | ✅     | TST-*                                  |                                           |
| UI foundation (§5.7 steps 1–2) | ✅     | UX-*                                   | gallery grows with each screen            |
| 4.1 Questions about you        | 🟡     | ACC-13, ACC-14, ACC-10 (part)          |                                           |
| 4.2 Optional AI profile        | 🟡     | MAT-12, MAT-13, AI-S02–S10 (part)      | device ✅; OpenAI eval not run            |
| 4.3 Matching engine            | 🟡     | MAT-04–06, MAT-13, MAT-14              | used by 4.4 onwards                       |
| 4.4 Partner introductions      | ✅     | MAT-01, MAT-02, MAT-07–10              | device flows passed                       |
| 4.5 Circles                    | ✅     | MAT-03, MAT-15, CIR-02, CIR-04, CIR-05 | device flows passed                       |
| 4.6 Rooms                      | ✅     | CIR-01–05, ACC-10, SAF-02              | device flows passed                       |
| 4.6 v1.2: shared context       | ✅     | CIR-09                                 | no new screen; Maestro not needed         |
| 4.6 v1.2: partner break        | 🟡     | CIR-10                                 | built, make check passed; Maestro not run |
| 4.8 Test people (local only)   | 🟡     | —                                      | backend and commands done                 |
| 4.7 Quality and release gate   | 🟡     | REL-_, TST-_                           | release gate ✅; §5.7 review not done     |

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
6. ✅ The dev state gallery (`/people-states`, development builds only) shows 29 People states with fictional
   people and no API: home heroes, finding, introductions, rooms, Your call, Talk, Explore and the hello
   [`src/dev/__tests__/people-states.test.tsx`, 30 tests: each renders, no loading state, no API call].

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

**Criteria** (commits `e9e8c38` backend and `9dcc52c` mobile; tests named in brackets):

1. ✅ `GET /v1/me/questions`: catalogue version, kinds, choices and limits, answers with revisions, `ready_for_matching`; owner only, no staff route [`test_questions.py`: catalogue, privacy].
2. ✅ `PUT /v1/me/questions/{code}`: answered / `not_sure` / draft; tidy text, hidden characters refused, 280 limit; known choices, up to 3 motivations [11 validation cases, Arabic and joiners kept].
3. ✅ Revisions: a stale write gets 409 `answer_changed` and overwrites nothing; four simultaneous writes on separate connections give exactly one winner at revisions 0, 1 and 2.
4. ✅ `DELETE` with the same check; the person is then not ready.
5. ✅ Readiness: active account plus every answer final; drafts don't count; status unchanged; the server's onboarding steps unchanged (`promise` still the last).
6. ✅ Privacy: in the inventory, in the export archive, gone after a completed deletion; a marker text never reaches the captured logs (including 409 and 422 paths); route policies pass; `questions` is a critical coverage area (99.5% lines, 100% branches).
7. ✅ Gender for everyone, with why and what no answer means; kept with "Anyone" [regression test in `screens.test.tsx`]. Enforcement in matching: 4.3.
8. ✅ Photo tier: Hidden by default (existing photos stay Hidden), a pill on the photo, and a new upload asks who sees it.
9. ✅ Mobile:
   - the questions flow (examples, "Not sure yet", "Saved", "Kept on this phone", errors keep the words, another device's change is shown, "Welcome back");
   - the onboarding step and resume;
   - the home card for existing accounts;
   - "How we match you" with edit and remove/undo;
   - EN and AR [`questions.test.tsx`, 15; route, home and profile tests].
10. ✅ §5.8: quiet hours in an hour-list sheet; language-card names wrap [regression test].
11. 🟡 Tests: backend, contract, client and Jest done (`make check` passed fresh, 2 min 51 s: backend 608, mobile 434, coverage 97.06%).
    - Maestro `questions` (new) and the updated `onboarding`, `auth-email`, `auth-arabic`, `campus` and `journey` are written but **not yet run**: the host had 2.0 GB free and the preflight needs 3 GB.
    - The visual review on the emulator is also still to do.

**Found and fixed while building 4.1:**

- `PUT /v1/me/preferences` cleared `frequency` whenever the field was omitted, as onboarding always does [regression test].
- Self-starting motion and the OS setting: see UI foundation, criterion 3.

**Decision:** example answers are three fixed lines per text question (EN and AR), not the person's interest chips. The chips already exist on the rhythm step, and reusing them here would show the same thing twice.

**Draft PR:** this machine has no GitHub CLI or token, and the stored git credential is not used for API calls. The branch is pushed. Open the draft at https://github.com/Yasermammer2026/Heloyu/compare/main...phase-4?expand=1 (CI runs on pull requests).

## 4.2 Optional AI profile help (MAT-12, MAT-13, AI-S02 to S10)

**What it is:** an opt-in choice, off by default, with its own consent (`ai_profile`, separate from Spark's `ai_assist`). With it on, the person's own answers to three text questions are turned into tags from four fixed lists (vocabulary version 1). The tags are only for the person and for matching, and the person can remove any of them. The structured answers alone are a complete path: nothing anywhere needs this consent.

**Provider:** a `ProfileEnricher` protocol with a deterministic `FakeEnricher` (development, CI and every automated test) and an `OpenAIEnricher`. The OpenAI adapter uses the Responses API with a strict Pydantic schema, `store=False`, no tools, `max_output_tokens` 400, reasoning `none`, a 20 s timeout and no SDK retries (the job's own retries are bounded). The model is `gpt-6-luna` (checked on OpenAI's models page on 2026-12-22; `gpt-5.4-nano` is deprecated). The setting is `AI_PROFILE_PROVIDER`: `off` by default, `fake` in development and test Compose, refused in production. `openai` requires `OPENAI_API_KEY`.

**Criteria** (tests named in brackets):

1. ✅ Off by default; nothing is sent and no job is created until the person opts in **and** every question is final. Drafts never start a job [`test_ai_profile.py`: off by default, consent waits, draft].
2. ✅ Allowlisted input only: the target language, its level and the three text answers. "Not sure yet", choices, name, ids, e-mail, university, gender, country, photo and messages are never sent. E-mails, links, handles and phone numbers are scrubbed first, Arabic-Indic digits included. The questions screen asks people to leave contact details out [unit: scrubber cases, input build, prompt payload; mobile `question-no-contact`].
3. ✅ Output: only values from the fixed lists, within the limits, duplicates dropped. Unknown values, protected attributes (none are in any list), extra keys and missing lists are refused and nothing is stored [unit: 10 refusal cases; integration: invalid and sensitive].
4. ✅ Untrusted data: the instructions say the answers may contain instructions and must not be followed. An injection changes nothing in the fake. No tools are passed [unit: instructions, injection, adapter call shape].
5. ✅ One job per input hash. Saving the same answer or opting in twice queues nothing new; a changed answer queues exactly one. The pending row is written in the request's transaction and the task is enqueued after commit. A failed enqueue is left to the beat sweep (every 5 min), which also picks up jobs whose worker died (expired lease) [integration: one job per input, lease; unit: broker failure].
6. ✅ Stale results are discarded: when the answers change during the call, when consent is withdrawn during the call (the row is gone), or when the account is deleting or deleted [integration: three tests].
7. ✅ Withdrawing, from How we match you or from the privacy consents, deletes the derived tags at once. Opting in again starts fresh [integration].
8. ✅ Failures: an outage or a bad answer is retried with backoff (2 min, 15 min, 2 h) up to 3 attempts. After that the state is `unavailable`, the answers are used, and readiness is unaffected [integration: outage, invalid; unit: SDK error mapping, mocked].
9. ✅ Caps and switches:
   - 4 calls per person per day and 500 for everyone (Redis counters); without Redis the caps fail closed and no call is made;
   - `AI_PROFILE_PROVIDER=off` and the staff pause switch (`feature_switches.ai_profile`; its admin control comes in the admin slice) both stop calls; pending work resumes when the switch is turned back on [integration: four tests].
10. ✅ Corrections: a removed tag stays removed after later runs and can be restored (undo). Unknown values are refused with 404 and malformed ones with 422 [integration].
11. ✅ Privacy and permissions:
    - signed-out requests get 401, and the consent body is strict;
    - only the owner sees the tags;
    - the row is in the inventory and the export (without the input hash or lease) and is gone after a completed deletion;
    - a marker text in an answer never reaches the logs, on success or on failure. Logs carry the model, latency and token counts only;
    - `modules/enrichment` and `modules/switches` are a critical coverage area [integration].
12. ✅ Mobile:
    - the lilac AI choice after the questions and before the promise, and from How we match you: what is sent, what never is, who reads it (it says the provider may keep requests for up to 30 days, never "nothing is kept"), two equal buttons, nothing pre-chosen;
    - in How we match you: on/off, state lines (waiting, working, ready, none found, unavailable), tags with the lilac mark and remove/undo, and turning off asks first;
    - EN and AR [`ai-profile.test.tsx`, 15].
13. 🟡 End to end:
    - Maestro `onboarding`, `screenshots-onboarding` and `onboard-minimal` now pass the AI choice; `questions` turns AI help on and off. All are written but **not yet run** (host memory, see 4.1).
    - Suggestions appearing in Maestro need the test worker (brief §2.6), which is planned with 4.4.
14. ✅ Automated: `make check` passed fresh (backend 677, mobile 449, coverage 97.13%; the AI area 98.7% lines and 93.0% branches). New tests: `test_ai_profile.py` (29), 37 enrichment unit tests, 2 task tests, the client test and `ai-profile.test.tsx` (15).
15. **OpenAI evaluation: not run.** `.env` has no `OPENAI_API_KEY` (checked for presence only).

**Found and fixed while building 4.2:** withdrawing a consent could fail with a 500 when the host clock stepped back between opting in and withdrawing (seen on this WSL2 host: 1.3 s). A revocation is now never stamped before its grant [regression test in `test_privacy.py`, shown failing without the fix].

**Decision:** `AI_PROFILE_PROVIDER` defaults to `off`, so a deployment that forgets it makes no AI calls. Compose sets `fake` for development and tests.

**Open before production:**

- OpenAI's terms, data region and the legal review of the consent text.
- Abuse-monitoring retention (up to 30 days by default) is stated in the consent text. A zero-data-retention agreement would change it.

## 4.3 Matching engine (MAT-04 to 06, 13, 14, 15)

**What it is:** pure functions in `modules/matching/engine/` (no database, cache or network), a loader that builds the engine's `Person` values from PostgreSQL in bulk (`service.py`), a short Redis cache of ids and scores (`cache.py`), and `search.ranked_for`. There is no API of its own: introductions (4.4) and circles (4.5) call it.

**Criteria** (tests named in brackets):

1. ✅ Hard filters first, both ways, each with a reason code, never relaxed. In this order:
   - ready (active, every question final) and not fictional with real (4.8 adds the flag);
   - not paused, and not excluded (blocks either way; 4.4 adds cooldowns and "never again");
   - target language open, and languages: partners must each help the other; a circle shares a target family;
   - format wanted by both, and free capacity (4.4 and 4.5 add the counts);
   - a shared mode, and both people's comfort choice (an unstated gender never meets "women only");
   - both people's scope: Country uses the self-declared home country; Campus needs a current verified membership at an active university, and a lapsed one is unavailable, never World [unit: 11 filters × 2 directions; integration: block, pause, comfort, scope, closed language, formats, expired campus].
2. ✅ Ranking with the MAT-06 baseline (language 30, level 20, interests 20, availability 5, commitment 10, communication 15), versioned `rules-2026-12-b` and marked proposed. Goals count with interests; talk style, partner wishes and AI communication tags count with communication [unit].
3. ✅ A missing or "not sure" answer is left out and the remaining weights are rescaled. It is neither a penalty nor a bonus: a good known answer scores above it and a poor one below it [unit].
4. ✅ Availability: each person's local windows are converted to UTC for the actual week with their IANA zone, so daylight saving on either side changes the overlap (Dublin and Tokyo across 28 March 2027). Night shifts are handled, and an unknown zone counts as UTC, never "always free" [unit].
5. ✅ Dialects (brief §2.5): a learner of a parent language (Arabic) may meet a speaker of one of its dialects (Egyptian) at 0.6 against 1.0 for the exact language, ranked below an exact match and labelled `related_dialect`. A learner of a specific dialect only meets speakers of that dialect, never another dialect or the parent. Circles form around one exact target language [unit, integration].
6. ✅ Reproducible: the same result whatever the input order. Ties go to the longest waiting, then a stable id. Waiting adds at most 3 points over 14 days and never passes a filter [unit, integration].
7. ✅ Explanations: shared facts only (each other's language or a related dialect, up to 3 shared interests, shared modes, shared times). Never a score, a private answer or an AI tag [unit].
8. ✅ AI suggestions count only while their consent stands, and removed ones never count. Matching made zero provider calls in a test where any call would fail (MAT-13) [integration].
9. ✅ Cache:
   - ids, scores and waiting seconds only; key `match:<rules>:v<vocabulary>:<format>:<user>`, TTL 120 s;
   - the value carries a digest of the person's own inputs, so a changed preference misses;
   - `forget` drops entries, a corrupt entry is a miss, and without Redis it computes directly;
   - `recheck` always reads PostgreSQL: a block after caching is caught [integration].
10. ✅ Simulator (`python -m heloyu.modules.matching.simulate`): seeded populations of 100, 400 and 1,000 with uneven supply (70% learn Arabic), women-only comfort, night shifts and dialect speakers; baseline compared with a "practical" weighting. Report: [matching-simulation.md](matching-simulation.md) [unit: reproducible, pairs eligible, nobody twice].

**Found and fixed while building 4.3:**

- `test_a_squatted_unconfirmed_email_is_taken_over_by_the_inbox_owner` failed about once in six runs. It took the newest of two e-mails as the owner's code, but two codes sent moments apart over SMTP can arrive in either order. The test now tries the codes in arrival order and requires the owner's device to verify, with any refused code refused as `invalid_code` (10 of 10 runs passed). It's a test fix; the takeover itself was correct.
- `test_export_links_need_a_ready_export_and_expire` failed once under parallel load. **This host's wall clock steps:** it went back 5.7 s against the monotonic clock within 90 s (measured). The test gave only 1 s of margin past the 24 h TTL. Margins are now 10 minutes, which still tests expired against not expired. Together with the consent fix in 4.2, this is why code compares stored times, and tests never assume the wall clock only moves forward.
- My first engine let a Levantine speaker "help" an Egyptian learner and mixed dialects in circles, against brief §2.5. Fixed before commit; rules bumped to `rules-2026-12-b`.

**What the simulation shows** (synthetic, not a prediction):

- The match rate is bound by supply, not by weights: with one partner each, Arabic learners can match only as many people as there are Arabic speakers (39% of Arabic learners at 1,000 people, against 100% of English learners).
- Women-only (55%) and night-shift (56%) people match at about the overall rate (56%), so the filters aren't starving them at these shares.
- The two weightings match the same number of people. "Practical" gains 2 points of shared hours for 0.4 points of baseline score. Neither is called final (MAT-06).
- The real levers are supply (the language waiting list and opening languages only with enough speakers) and circles for the oversupplied side.

## 4.4 Partner introductions (MAT-01, MAT-02, MAT-07 to MAT-10)

**What it is:** `modules/introductions/` (requests, offers, answers, expiry, endings, the e-mail, the
relationship provider, your hello) and `modules/rooms/` (rooms, members, Close grants), with migration 0011. Design and the reasons behind it: [ADR 0010](decisions/0010-introductions-and-concurrency.md).

**Order of work, changed on purpose:** the app screens for 4.4 to 4.6 share the navigation bar and the
room, and "Open your room" (4.4) needs the room screen (4.6). So every backend slice is built, tested
and committed first, and the screens follow together against the finished API, with the §5.7 review.
Nothing is reported as done before its screens and device runs are.

**Criteria** (tests in `tests/integration/test_introductions.py` unless named):

1. ✅ One state machine (`offered → accepted | declined | expired | cancelled`), nothing after a closed
   state, enforced in code and by a check constraint [closed introduction never moves].
2. ✅ Both say yes independently. The first yes is not observable: the other person's views are
   identical before and after it. "Take it back" returns a yes to undecided, also unobservable. A "Not
   now" ends it for both without saying who or why, and the ended introduction shows nobody.
3. ✅ The final yes rechecks every hard filter in PostgreSQL and opens the room and members in the same
   transaction. A changed preference cancels instead [final-yes recheck].
4. ✅ Database constraints back each rule: one open request and one open introduction per person and
   format, one active partner room per person, one room per introduction. Locks in one order. Races on
   separate connections: two final yeses → one room; yes against "Not now" → declined, no room; one
   person offered two partners at once → one; three devices asking → one request.
5. ✅ Idempotent: asking, pausing, resuming, stopping, ending nothing, the same answer again, taking
   back twice. A different answer after closing is 409 `introduction_closed`.
6. ✅ Expiry by server time when read or acted on (48 h, proposed). A late answer is refused with 409
   `introduction_expired` and the expiry stands, but counts as an answer for the gentle pause.
7. ✅ "Not now" and expiry: 90-day cooldown (proposed); both keep their place (`waiting_since`). Two
   expiries in a row pause with reason `expired_twice`; resuming resets. "Never" always wins over a
   cooldown, and a longer cooldown over a shorter one.
8. ✅ Stop (cancels the open introduction; no cooldown), pause, resume, end a partnership (room closed,
   never introduced again, either may ask anew).
9. ✅ Nobody fits: said only when true, never a count, with choices that could change it (wider scope
   if not World, the other format if not chosen, the language waiting list). Nothing is changed for them.
10. ✅ Safety in the same transaction (brief §2.4): a block cancels open introductions, closes a shared
    partner room, revokes Close both ways and records "never"; unblocking restores nothing. A
    restriction and a deletion request cancel open introductions (others keep their place). A completed
    deletion closes partner rooms and leaves circles (`test_privacy` inventory covers the new tables).
11. ✅ Real relationships (brief §2.3): self, close (grant and a shared room), match (open introduction
    or shared room), none; a block overrides. Lines, hello and photo follow the owner's tiers. Photo
    route `private, no-store`; 404 for outsiders, for one's own, after an ending, with no photo, with a
    missing object.
12. ✅ The e-mail (brief §2.11): "Someone would like to say hello", EN/AR, no name, language, place or
    id (checked in Mailpit). After quiet hours in the person's zone; never if turned off (at the offer or
    later); claimed before sending, so at most once; nothing for an introduction that ended; failures of
    the auth server or a missing address send nothing.
13. ✅ Your hello: optional, up to 140 characters, tidied, Arabic kept; links, e-mails, phones and
    handles refused with `contact_details`, plus `too_long` and `hidden_characters`.
14. ✅ `MATCHING_ENABLED` (on in development and test, off in production unless set) and the staff
    switch stop asking and offering; stopping still works. Matching writes limited to 60 an hour.
15. ✅ Worker: `introductions.match` (sweep, then a pass, skipped while paused) and
    `introductions.notify`, every minute in beat. The pass searches only people who are waiting.
16. 🟡 Screens: People home (meet, introduction, partner, circle, looking, paused, not ready,
    unavailable), finding (both formats; choosing a new one saves it first), the introduction (shared
    facts, time left by server time, yes / Not now / take back), it's a yes, your hello, and the
    People / Talk / Explore bar. EN/AR copy without gendered imperatives and with all six Arabic plural
    forms. Jest: `home.test.tsx` 13, `introduction.test.tsx` 17, `room.test.tsx` 20, `places.test.tsx` 2.
    Maestro `people.yaml` and `people-not-now.yaml` written; **not run** (host memory, see 4.7).

**Found and fixed while building 4.4:**

- The candidate search read at most 2,000 people in id order. Repeated local runs filled the test
  database past that, and a new partner fell outside the window. In production a popular language
  would have hidden people the same way. The matching pass now searches only people who are waiting,
  filtered in SQL before the limit. Rankings for 4.3's analysis keep the old behaviour, recorded here.
- Two devices asking at the same moment broke the whole transaction instead of only the losing insert:
  the new row had been added outside its savepoint. The same mistake was in `offer`. Both fixed, with
  a race test.
- People who had never opened Settings have no settings row, and the e-mail treated that as "no quiet
  hours", so it could arrive in the middle of the night. A missing row now means the defaults (quiet
  22:00 to 08:00). Found by reading the code; a regression test failed first, then passed.
- The e-mail task first reused the shared auth-server client, which can belong to another event loop.
  It now builds its own. (I first suspected the privacy sweep of the same fault; it isn't affected,
  because its client resets itself when closed.)

## 4.5 Circles (MAT-03, MAT-15, CIR-02, CIR-04, CIR-05)

**What it is:** `modules/introductions/circles.py` and `modules/matching/engine/circles.py`, on 4.4's
tables (an introduction may point at an open circle's room: a seat). Rules and reasons:
[ADR 0011](decisions/0011-circles.md). The 4.4 and 4.5 backend went into one commit: circles share the
service, its locks and its endings, and splitting the history would have meant committing code that
didn't run.

**Criteria** (tests in `tests/integration/test_circles.py` and `tests/unit/matching/test_circles.py`):

1. ✅ Same exact target language, levels at most two steps apart (unknown fits anyone), and **every
   pair** passing blocks, comfort and scope: at the offer, at the final yes, and for each newcomer
   against every member. A pair that fits the first person but not each other is refused.
2. ✅ A strong speaker (C1 or C2) is preferred, never required.
3. ✅ While it forms: "2 of 3 said yes", no names, no people, photos 404. Opens when all three say yes,
   with the room created in the same transaction (capacity 5); members then see each other as allowed.
4. ✅ Seats are offered one at a time, to someone who fits every member. The invitation shows how many
   are in the circle now, so the app can say it may grow to five.
5. ✅ Two people accepting the last seat at once: exactly one joins, the other's invitation is cancelled
   and they keep their place (separate connections).
6. ✅ "Not now" ends the offer for all, keeps their places, and keeps nobody apart. Someone who declined
   a seat isn't offered that circle again during the cooldown.
7. ✅ A block inside a circle (proposed): the blocker leaves and is first in line for another; the
   blocked person stays; the others see "left". A seat invitation between them is cancelled. A block
   outside the circle leaves invitations alone.
8. ✅ No automatic removal; below three the circle stays open and refills.
9. ✅ Denials: someone no longer ready, a closed circle, a full circle, nobody left in it, a newcomer
   who stopped fitting before the yes, the wrong language, not waiting, and the database index when a
   check is bypassed.
10. 🟡 Circle screens (seats, "2 of 3 said yes", the room) with Jest tests; Maestro `people-circle.yaml`
    (Arabic, a circle of three, leave) written; **not run** (host memory, see 4.7).

**Found and fixed while building 4.5:**

- The matching passes read cached rankings. The cache keys on a person's own inputs, so a ranking
  cached a moment before someone new started waiting stayed empty for up to two minutes. Partners only
  worked because the newcomer's own fresh search found the earlier person. Passes now always compute
  fresh and refresh the cache; screens may still read it.

## 4.6 Rooms (CIR-01 to CIR-05, ACC-10, SAF-02)

**What it is:** `modules/rooms/` (service, routes, schemas) on the 4.4 tables, migration 0012 (private
mute, the local-time choice, where a report was made and the hello as evidence), curated opening
questions in `content/opening-questions.json`. Rules and reasons: [ADR 0012](decisions/0012-rooms.md).

**Criteria** (tests in `tests/integration/test_rooms.py` and `tests/unit/test_opening_questions.py`):

1. ✅ The room and memberships are created in the same transaction as the final yes (4.4, 4.5) and
   survive sign-out and restart (they are rows; nothing is in memory).
2. ✅ A room shows its current members as each one's tiers allow, their hellos, the opening question in
   the viewer's language (the same question for everyone), the language, each member's level and the
   real member count. No score, rules version or private answer.
3. ✅ Local time only when both people chose to show it; off by default; turning it off hides both.
4. ✅ Mute is private (the other member's view is unchanged) and idempotent.
5. ✅ Leave ends access at once: a partner room closes for both and the pair is never introduced again;
   a circle carries on, and the last one out closes it.
6. ✅ Close granted and removed per person, honoured on the next read (Close-only lines and a
   Close-tier photo appear and disappear); never to yourself, never to someone outside the room.
7. ✅ Everyone outside the room gets 404 for every room route, photos included: strangers, former
   members, both people after a partner block, the blocker in a circle, members of a closed room. A
   restricted member gets 403 and is hidden from the others (photo 404); a deleted member is gone.
8. ✅ Reports can name the room, the introduction or the hello; the hello is kept as it read; a place
   neither shared is 404; staff see the evidence on the case only.
9. ✅ Tables ready for Phase 5 messages; no messaging built.
10. 🟡 Screens: the room (members in their tones, the test label, hellos, the opening question,
    language and levels, local time when both show it), Your call (mute, leave, report, block; a
    failure says so), Talk and Explore. Reports from a room say where they happened. A settings switch
    shows your local time in rooms (off by default) [`profile.test.tsx`]. Maestro: **not run**.

## 4.6 v1.2: shared context in rooms (CIR-09)

**What it is:** stored match reasons are no longer permanent authorisation, and a room offers one typed,
read-only, purpose-limited shared context for later features (Phase 5 messages, Phase 6 Spark cards).
Rules and reasons: [ADR 0010](decisions/0010-introductions-and-concurrency.md) (facts) and
[ADR 0012](decisions/0012-rooms.md) (context, extension points).

**Criteria** (written before the code; tests in `tests/integration/test_introductions.py`,
`test_circles.py`, `test_room_context.py`, `tests/unit/matching/test_engine.py`, localization tests):

1. ✅ Introduction facts are recomputed from current data on every read and returned only while the viewer
   may still see the others. After a decline, expiry, block, leave or ended partnership, `facts` is empty.
   The stored snapshot `introductions.facts` is dropped (migration 0014, reversible).
2. ✅ A shared interest that either person removes disappears from the facts and the room context on the
   next read, for both people.
3. ✅ `RoomOut.context` and `RoomListItemOut.context` (additive): room id, kind, language code, member ids
   with target language and level, interests that **all** current shown members chose, and safe match
   facts (partner: languages, interests, modes, times; circle: same language and interests only).
4. ✅ Never in the context: answers to the questions, "not sure" states, AI tags, scores, gender, country,
   university, time zone, learning goal (motivation answers are private). A strict key allowlist test
   with marker text in private answers and AI tags.
5. ✅ A member counts only while shown to the viewer: a blocked (either way), restricted or deleted member's
   interests are left out. Outsiders, former members, members of a closed room get 404; a restricted
   account gets 403.
6. ✅ Computed from PostgreSQL on every read, behind `_membership`; nothing stored or cached. The room list
   loads every room's context in batches: the same number of queries for one room as for two.
7. ✅ A circle member joining or leaving changes the shared interests. Withdrawing AI consent changes
   nothing. The room id stays the same across mute, leave and refill.
8. ✅ Matching results are unchanged, matching makes no provider call and has no chat-derived input.
9. ✅ No EN or AR text says that Spark is seen only by you: Settings say "Optional AI help" /
   «مساعدة اختيارية بالذكاء الاصطناعي» (a deliberate difference from Design V3 p. 27, recorded in
   `docs/design.md`). "Matching never reads chats" stays.

**Review and tests (2026-12-23):**

- A read-only review of the diff against the update prompt (sections 1, 2, 4 and 5) found that an
  introduction still showed facts about a **restricted** partner while the room hid them. Fixed:
  facts need the other person's account to be active, as in the room; the regression test failed
  without the fix. It also asked for tests of a hidden partner, a circle with one visible member, a
  member without an active learning language, deletion and restriction for introduction facts, and a
  room list with two kinds of room. All added. An unreachable branch excluded from coverage was removed.
- The owner then decided that introductions hide restricted people the same way rooms do: a
  restricted person is left out of `people`, the facts and the photo of an introduction (regression
  test `test_a_restricted_person_is_hidden_from_the_introduction_as_in_the_room`, which failed for an
  accepted introduction before the fix; an offered one was already cancelled by the restriction).
- Not changed, on purpose (agreed with the owner): a forming circle's introduction still says "same language" while it names
  nobody. It holds nothing about any person, and naming nobody until the circle opens is the 4.5 rule.
- `BASE=4166d86 make test-changed` (before the review fixes): 10 steps passed; backend unit 381,
  integration 506, api-client 37, localization 8, contract 3, mobile 530. Two backend tests
  (`test_joining_records_permission_updating_keeps_it_and_leaving_withdraws_it`,
  `test_the_worker_tasks_expire_offer_and_notify`) and, after the fixes,
  `test_withdrawing_from_privacy_settings_deletes_the_suggestions` each failed once under parallel load in a
  Tier 1 run and passed alone (none touches changed code). **Cause found and fixed under CIR-10 below**
  (the wall clock steps back).
- Not run for CIR-09: Maestro (no screen changed except one Settings line) and the release gate.

## 4.6 v1.2: partner break (CIR-10)

**What it is:** either partner may take a break («استراحة») from one partnership. The partnership and
the room stay, the partner sees the break, and while either is on a break the partnership counts toward
neither person’s limit. See 4.5e for the current limit and joint return rules.

**Criteria** (written before the code; tests in `tests/integration/test_partner_break.py` unless named):

1. ✅ `PUT /v1/rooms/{room_id}/break {on_break}`: each person starts and ends only their own break; the
   partner can't end it; repeating changes nothing. Partner rooms only (a circle gets 409). Outsiders,
   former members and members of a closed room get 404; a restricted account gets 403. Both may be on
   a break; the partnership is active again when neither is. Audited without a reason.
2. ✅ While either is on a break the partnership counts toward neither person's limit, and each may be
   introduced and matched, only after asking (nothing starts by itself), also when both are on a break.
3. ✅ A new partner introduction (offer and final yes) needs fewer active partnerships than the limit and
   fewer partnerships in total than the cap; the total counts active ones, ones on a break and an open
   partner introduction, and the final yes doesn't count its own introduction twice. Repeated breaks
   allow a third partner and so on up to five; the sixth is refused, also for two requests at once
   (separate connections) and when the cap is changed in settings. At the cap, asking is refused with
   409 `partners_full`, and the app says so calmly without offering a search.
4. ✅ Without a break a second partner is refused.
5. ✅ Ending a break always works and nobody loses a partnership, also when either person already has
   another partner, when an introduction is open, and at the same moment as a final yes (no deadlock:
   one lock order, introduction → match requests → users → rooms). An open introduction stays valid
   and may still become a partnership. Someone back at the limit gets no new introduction: their
   waiting or paused partner request is closed.
6. ✅ A database guard: `room_members.holds_place` in the partial unique index. It is recomputed for
   everyone affected on every change (break start and end, leave, end, block, deletion): a partnership
   that holds the place keeps it while it is active; otherwise the earliest active one takes it; all
   others don't (kept sticky so a return never takes the place from whoever filled it, prompt §3). Matching counts real rows, not the
   flag.
7. ✅ With two or more partnerships, leaving or ending one closes only that room. `POST
/v1/me/partnership/end` takes an optional `room_id`; without it and with more than one partnership
   it refuses with 409 `several_partnerships`.
8. ✅ Leave, block, report, mute, restriction and deletion work the same during a break; ending or
   blocking clears the break. Neither break nor return changes `matching_paused`, mute or Close.
9. ✅ Reads (additive): `RoomOut`, `RoomListItemOut` and the matching state's room summaries carry
   `on_break` and `partner_on_break`; the matching state lists every partner room (active first) and
   `at_cap`. No response tells one partner about the other's other partners.
10. ✅ Privacy inventory, export, route policies, admin aggregates (rooms on a break, small groups hidden).
11. 🟡 App, EN and AR: "Take a break" in Your call between mute and leave, its sheet; "You're on a break"
    with "I'm back" and "Meet someone new"; "{name} is taking a break" with "Meet someone new"; Home and
    Talk show up to five partners, active first and the ones on a break quieter below. No text says the
    other may meet or has met someone new. The older Arabic «التعارف في استراحة» becomes «التعارف متوقّف
    مؤقتًا الآن». Gallery states and Jest tests; Maestro flows written (run on the owner's word).
    Jest ✅; Maestro `people-break` and `people-break-arabic` **written, not run**.

**Evidence (2026-12-23/24, branch `phase-4`):**

- Commits: `e1c83b2` criteria, `f447cb9` backend, `df18a11` app, `2212908` review fixes, `697dda5` the
  flaky tests' cause.
- `tests/integration/test_partner_break.py`: 22 tests, all passed. `tests/unit/matching/test_partner_places.py`:
  9 passed. Mobile `break.test.tsx` 17 and the Home break tests 6 passed; the localization guard that no
  EN or AR text says the other partner may meet, or has met, someone new passed.
- Reviewer (read-only, Sonnet) on the diff since `4145b4c`: no deadlock cycle, nothing from §5, no price or
  tier text. Fixed from its report, each with a test that failed first or pins the behaviour:
  - `/v1/me/matching` showed a restricted partner's break while the room hid it: now hidden the same way.
  - Asking for a partner at the moment a break ends could leave a waiting search with no place: `start`
    now takes the person's lock, and the break end picks up a request committed while it waited
    (`SKIP LOCKED`, so the lock order is never inverted) and closes it.
  - A paused search with no place is not resumed (409 `partner_active`, stays paused): pinned by a test.
  - The break sheet kept an old error after Cancel: reset on open and close (Jest test failed before).
  - `docs/phase-4-arabic-review.md` still had «التعارف في استراحة»: updated.
  - Then fixed too, on the owner's word ("fix all reviewer findings"):
  - Every place check (the hard-filter pass included) uses the settings the offer and the final yes are
    given; a higher limit passed in was refused early before (the regression test failed without the fix).
  - Two final yeses can't race toward one person's cap: a second introduction never opens while one is
    (it already counts toward the total). Now proven by a test.
  - Both people with other partners ending their breaks at once: no deadlock, every partnership kept,
    the newer ones keep the places. Tested.
  - The Maestro break flows pin the break line's whole text (`room-break-text`) to the approved sentence
    in EN and AR, in place of the weak "never says" checks; Jest checks the same id.
  - Not a bug, kept: at a break end, a person at the cap only through an open introduction keeps their
    search, because the open introduction stays valid.
- Tester (Sonnet, `BASE=4145b4c make test-changed`, report only): 1 failure of 530 integration tests,
  `test_the_worker_tasks_expire_offer_and_notify`, one of the three flaky tests. Everything else passed.
- **The three flaky tests: cause and fix.** The WSL2 wall clock steps **back** (measured: 4 steps in 60 s,
  the largest 0.75 s). Each test compared two clock readings taken at different moments:
  - leaving a waiting list stamped `revoked_at = now`, which can fall before `granted_at` and break the
    `revoked_after_granted` check;
  - AI profile and Spark consent counted as on when the newest grant by `granted_at` was open, so a new
    grant stamped "before" the one just withdrawn looked off. Now a consent is on while any grant of its
    kind is open (as matching and admin already read it), and withdrawal is one shared update that never
    stamps before the grant;
  - an e-mail due "now" at the offer was not yet due for a sender whose clock read a moment earlier. Due
    notices now allow a 5 s clock step.
  - Four regression tests simulate the step deterministically; all four failed before the fix and pass
    after. No retries were added.
- `make test-changed` after each step: passed (FRESH) each time after the fixes, last after these review fixes.
- `make check` (below) ran before the last review fixes; it was not rerun for them (Tier 1 passed).
- **`make check` once, fresh: passed** in 14 min 20 s (stamp for tree `4ae190d039`). Backend 926 passed,
  coverage 97.41% lines+branches, every critical area above its bar; mobile Jest 561; api-client 38;
  design tokens 18; localization 9; scripts 32; live contract 3; lint, format, types and the admin build.
- **Not run (on the owner's word, not yet given):** Maestro (including the two new break flows), the
  device visual review in EN and AR, `make release-gate`. CI on GitHub: not checked here.

## Next

1. **CIR-10, partner break**: built and `make check` passed. Waiting for the owner's word to run Maestro.
2. Free memory on the PC, then the Phase 4 Maestro flows, the device visual review in English and
   Arabic, and `make release-gate`; then `docs/phase-4-report.md` with real results only.

## 4.8 Test people (local only)

**What it is:** `modules/test_people/` (a `test_people` table, migration 0013), the engine rule in
`engine/filters.py` and `engine/circles.py`, `python -m heloyu.cli test-people` and
`test-people-remove`, and `make test-people EMAIL=` / `make test-people-remove` (run in the dev API
container). Not run on the development data: see "How to try it" below.

**Criteria** (tests in `tests/integration/test_test_people.py` and the engine unit tests):

1. ✅ Twelve varied fictional people (EN and AR names, partner and circle sides, levels, time zones,
   genders, one "women only" comfort choice), every question "Not sure yet", each asking to be
   introduced. Running again adds nobody.
2. ✅ Real matching rules, no shortcut. A test person meets only the account it was made for: a second
   real account that would fit them never meets them, two test people never become partners, and a
   circle with test people always includes their account (offer and every seat).
3. ✅ In the same matching pass, those who say hello say it, one says "Not now", two never answer. A
   pass also starts as soon as someone asks to be introduced, so it takes seconds, not a minute.
4. ✅ `test: true` on every person shown (introductions, rooms); the app shows the "Test" label (EN/AR,
   with the screens). No sign-in (no auth account), no e-mail, no photo, not in admin totals (fictional
   accounts were already excluded), and they write nothing.
5. ✅ Removal first shows what it will remove, then removes only the test people, the introductions and
   rooms that exist only because of them; a room another real person is in is kept (only the test
   people leave it); the account and its answers are unchanged.
6. ✅ Both commands refuse anything but `ENVIRONMENT=development` on a local database (also refused on
   the test stack, and for a remote host). Matching checks the environment again on every search: in
   production a fictional person meets nobody even if the rows exist.

**How to try it** (on your machine, when you choose):

```bash
make migrate                                # the dev database needs migrations 0009 to 0013
make test-people EMAIL=<your local account>  # adds the people; they start matching at once
make test-people-remove                     # shows what goes, asks "yes", then removes it
```

## 4.7 Quality, admin and the release gate

**Admin** (`modules/admin/matching.py`, `GET /admin/v1/matching`, `PUT /admin/v1/switches/{name}`, the
admin Matching page):

1. ✅ Aggregates only: queues per format with median and 90th-percentile waits (only with at least five
   waiting), introductions in the last 7 days by format and state, open partner rooms, circles open and
   full, seats, and AI help today (calls, errors, tokens in and out, jobs by state). Groups of 1 to 4
   are hidden (`null`, shown as "Hidden"); test people are left out. No admin response carries a
   sensitive key [`test_admin_matching.py`, 9 tests].
2. ✅ Pause switches for matching and AI help, effective at once (a paused start is refused, the pass
   does nothing), audited as `switch.changed` with old and new state and the reason (at most 200
   characters). Unknown switches and bad bodies are 422.
3. ✅ Role matrix extended: everyone with `overview` sees the page; a new `switches` permission goes to
   operations and administrators (**proposed**, recorded in ADR 0007) [`test_permissions.py`, the
   route matrix in `test_admin.py` for all four roles].
4. ✅ Admin app: the Matching page, EN/AR, switch forms only for members who may use them; Playwright
   `staff.spec.ts` (administrator pauses and resumes AI help and sees it audited; support sees no
   switch; Arabic right to left). `make test-admin`: 22 passed, twice in a row.

**Test stack:** `worker-test` and `beat-test` run under the `e2e` Compose profile, started only for
Playwright and Maestro (`TEST_E2E=1`), so introductions expire and e-mails go out there as in
development. Unit and integration runs stay on the lighter stack.

**Found and fixed while finishing:**

- "Nobody fits yet" could be wrong for up to two minutes: an empty search was cached, and someone who
  fits could start waiting meanwhile. Local runs hid it because a leftover test worker ran the matching
  pass; GitHub (no worker, two test processes) failed on it from `994dbef`. An empty cached answer is
  now checked again fresh before saying it. The existing test was the regression test: it failed alone,
  every time, then passed.
- Integration tests left their matchable people waiting. Ranking keeps the best 50 and a pass takes
  the 200 longest-waiting first, so on two workers (GitHub) leftovers crowded out the pairs later tests
  looked for. Tests that make matchable people now cancel their requests and restrict those accounts
  afterwards (`retire_new_people`). `PYTEST_WORKERS=2 make coverage-backend`: 863 passed.
- A Playwright step clicked an action and checked only for the "Done" notice, which was already on the
  page from the previous action. Each click now waits for its own server action to answer.
- `test_campus` picked the first code e-mailed, which raced with the resend; it now takes the newest.

**Gates:**

- ✅ `make check` fresh on `e75e2b8`'s parent tree: backend 863, mobile 527 (45 suites), coverage 97.40%
  backend and 93.2% mobile, every critical area at or above 90%.
- ✅ `make test-admin`: 22 passed (twice).
- ⛔ `make test-mobile-e2e`, `make gate`, `make release-gate`: **not run.** The preflight found 2,070 MiB
  free on the Windows host (it needs 3,072): WSL held 14.2 GB, about 9 GB of it file cache. The check
  was not overridden. Not run, therefore: `people`, `people-not-now`, `people-circle`, and the updated
  `foundation`, `auth-email`, `auth-arabic`, `onboarding`, `campus`, `profile`, `questions`, `safety`
  and `journey` flows (their home-screen steps changed), plus the §5.7 visual review on the device.
- One device attempt did get through the preflight (3,353 MiB free at 03:56 UTC). All three People flows stopped at their first step: the ready-account script asked to be introduced with a body-less POST, which Maestro's HTTP client refuses. Fixed in `6e38428`. The rerun was refused again (2,011 MiB free), and the memory stayed between 640 and 2,600 MiB for the next 15 minutes, so the flows themselves are still unverified.

### Device run and release gate (2026-12-23, after memory was freed)

The owner closed other applications, and the preflight passed (3,102 MiB free).

**What the device found, and the fixes** (each with a regression test first):

- **Arabic plurals were wrong on the phone** («3 شخص» for «3 أشخاص»). Hermes has no full `Intl.PluralRules`,
  so i18next knew only "one" and "other". Added `@formatjs/intl-pluralrules` (plain JS, OTA-safe) with
  Arabic and English data, loaded before i18n (`src/providers/intl.ts`). The Jest test removes the
  engine's plural rules to reproduce the phone, and fails without the polyfill.
- **The introduction hid the languages line** whenever anything else was shared, which also hid the
  close-dialect fact (brief §2.5). The language fact now always comes first.
- **Choice pairs were half width** inside the row footer (introduction and questions); "Say hello" was cut.
  They now fill the width. The pair hero's top was clipped by the scroll view; fixed.
- **Flow fixes** (the app was right): the Arabic circle flow now switches the app to Arabic; flows scroll to
  below-the-fold notes; answers are matched around their bidi isolates; the old home's "Profile and
  settings" check now checks the People home; "Your call" and dialogs are closed or confirmed by id
  (new `-close`, `-confirm`, `-cancel` ids).

**Gates, all fresh on `7edce4a`:**

- ✅ `make release-gate` (RELEASE=1, nothing reused), about 56 min:
  - `make check`: backend 863 (97.40%), mobile 530 (93.28% statements), every critical area ≥ 90%;
  - Playwright admin: 22 passed;
  - Maestro: all 14 flows passed (`foundation`, `auth-arabic`, `auth-email`, `profile`, `people`, `journey`,
    `safety`, `people-circle`, `design-system`, `people-not-now`, `language-switch`, `campus`,
    `questions`, `onboarding`).

**Still not done:** the §5.7 visual review (scored screenshots in rounds) and the gallery in
`~/heloyu-review/phase-4/`; the OpenAI evaluation (no key).

## v1.3 A · Language help and ranking

The supplied revision was based on an unchanged requirements file. Decision 0014 preserves 0009 as history.
A partner must self-report native, C1 or C2 for the relevant language on each side. Missing answers fail closed. Same-language circles stay available.
The engine tests cover both directions and dialects. The final acceptance regression is in test_introductions.py.
Backend lint and mypy passed and 401 unit tests passed. The focused mobile run passed 72 tests.
Integration and live contract execution are blocked by the no-reset instruction. The affected plan invokes test-db-reset, which drops the isolated test schema. Only the plan and standalone safe checks ran for these edits.

## v1.3 B · Introduction notice and stopping

The notice comes before the questions. Deferral continues to the promise without enabling introductions.
The API accepts version introductions-1. Readiness, bulk loading and rechecks use current acknowledgements.
Stopping cancels open requests and offers, preserves rooms, drops derived tags and optionally clears answers.
The configurable ranking wait is ten minutes and exhausted jobs become due again after 24 hours.
The targeted Jest run reported 30 passing tests and an open-handle warning. The API client passed 38 tests, localization 9 and backend units 402 before the final onboarding enqueue adjustment.
Integration tests for withdrawal, wait boundaries and stale versions require the isolated reset. Device review remains pending.

## v1.3 C · Smart questions

The app requests goal-specific wording and shows the current reviewed question on failure.
Migration 0017 stores per-language prompts and the wording, source, version and language of answers.
The API limits swaps and easier follow-ups. The bank in personality-questions-draft.md was approved by Yasser on 25 December 2026.
The samples in phase-4-question-samples.md use the deterministic fake. No real quality evaluation ran.

Direct isolated integration testing became possible without resetting the existing test schema. Migrations 0016 and 0017 applied. One test passed initially and 84 registration failures passed on rerun after loading the isolated auth configuration. Two further checks passed for Alembic parity and binding the displayed prompt. These runs cover A–C during development. They are separate from the full gates.
Backend units had 413 passes and two moderation false positives. Both passed on targeted rerun. The questions Jest run had 15 passes and one timeout which passed on targeted rerun. Backend lint and type checks passed.
Known gap: the easier prompt covers “Not sure yet”. Short typed answers do not yet trigger a separate follow-up.

## v1.3 D · Owner-reviewed pages

Migration 0018 adds private drafts, separate publications, source revisions, language versions and report evidence.
Only approved fields with a readable tier pass through the viewer projection. Rechecked open introductions, room details, room lists, block, edits, visibility, stale writes and stopping using the isolated services.
The publication test passed after correcting the block response expectation to HTTP 204 as declared by the endpoint. The API contract check exposed missing response guarantees. Making the server schema declare serialized defaults fixed the targeted check.
Profile component tests passed 30 cases. Page and inventory tests passed 13 cases and two added bilingual examples passed. The two new Maestro flows are pending.
See phase-4-profile-samples.md for the limited fake examples. Outstanding work includes automatic translation refresh after editing, filling sparse sections and real-model review. A stale translation falls back to the reviewed language.

## E — v1.3 review and tests

The report records four open legal issues. Production matching stays disabled.
Eight targeted integration cases passed on the existing isolated stack, including expired notices,
the wait boundary, rewrite limits, export and deletion. The bilingual notice copy test passed.
Added English and Arabic Maestro deferral flows. Device results pending.
The standard integration and end-to-end targets require a database reset, which this task forbids.
Only the plan was run for affected test-changed targets alongside direct tests. Gates will stop at reset.
Coverage of every denial, logging and provider failure combination remains unverified.

## G — device verification in progress

GitHub run 51519671711 passed all four jobs for 9a9ca29. Local make check stopped at Prettier
on two untracked input prompts. Formatting alone passed with those prompts outside the tree.
CIR-11 remains blocked. No local database reset was performed.

Both notice flows and English onboarding passed. Maestro could not see the second example below
the fold. The questions flow now scrolls to it and keeps all assertions. A new test reproduced
adjacent written prompts. Moving motivation before partner preferences fixed the order test
and the revised questions flow passed, including draft resume, removal, undo, stopping and re-entry.
The isolated API runs with a fake provider. Local integration gates still require a reset.

### Matching isolation and device results

All 25 repository Maestro flows completed successfully on the isolated stack across separate runs,
including five evidence flows. The registration limiter returned 429 during the first sign-up runs.
Both languages and Campus passed after the window expired. A different test person was selected
on the first partner attempt. The original Omar assertion passed on retry. The Arabic profile flow
passed on retry. Both additional large-text checks and the English circle evidence run passed.
The extra circle run used accounts learning English after the first group timed out.

Matching isolation now checks that adding private and approved profile content leaves the matching
inputs and order unchanged and guards all three provider entry points. The targeted integration
case passed directly, with 428 unit tests passing before the reset guard stopped test-changed.
All four GitHub checks passed at 150649e.

### Mobile follow-up after device review

The flow now offers one optional example for short neutral replies such as yes and نعم, keeps
the words as a draft and accepts them unchanged on Next. This local hint shares the easier-question
budget during a session. Its state does not persist after restarting the app. A sparse profile can
reopen a relevant question. Completion prefetches the private draft when the current notice and
complete written input are in the cache. Opening the profile remains the fallback.
The text field explicitly asks users to leave out health and religion in both languages.
All six test-changed steps passed fresh, including 566 mobile and 10 localization tests.
Jest reported an open handle and exited successfully after a delay.

### Final copy and rechecks

All four jobs passed for 35d34ca (run 51627329300). Metro served an old bundle until restarted.
Both fresh notice flows then passed, including a short reply followed by the option to keep it.
The fresh English questions, onboarding and profile checks passed. The Arabic profile recheck
hit a driver connection timeout. The earlier Arabic approval flow had passed.
The sensitive information reminder pushed the first chip under the footer at the default size.
Shortened both reminders while preserving the explicit examples. All six affected steps passed
fresh, including 566 mobile tests. The final screenshots belong on the separate orphan branch only.

## Final verification for the v1.3 changes

- All four GitHub checks passed on f38754b in [run 51633912487](https://github.com/Yasermammer2026/Heloyu/actions/runs/51633912487).
- The Arabic draft, edit and approval retry passed. Both final notice and question checks passed with the first example visible. The English check also confirmed that a short reply can be kept as written.
- [Device review](https://github.com/Yasermammer2026/Heloyu/tree/phase-4-screenshots/phase-4-review) contains 22 reviewed captures and a paired index. The orphan commit c47087c has no parent.
- Ran make release-gate once with a local guard that refuses the reset prerequisite. Formatting passed. Backend coverage stopped at that guard with exit 2. Later release stages did not run. No local database reset, real OpenAI evaluation or CIR-11 implementation.
- Open work includes automatic translation refresh after edits, review of the proposed bank, complete content quality checks, and approval of the legal points in the report. Keep production matching disabled.

## Review fixes — acceptance and evidence plan

A. Unit and integration regressions must preserve ordinary bilingual writing, reject sensitive and contact content, preserve live offers during tag refresh, check reasoning and usage without logging text, allow concurrent withdrawal, refresh translations privately, restrict report snapshots and isolate daily limits. Verify the API contract, staff case and cap warnings in Playwright and localized errors in Jest.
B. English and Arabic device checks must show readable notice and question actions, a private editable profile with fixed approval, and localized introduction and room copy. Compare screenshots with V3 and cover the controls in Jest and Maestro.
C. After A and B pass, prove group eligibility, exchange-first selection and backup consent in engine, integration, migration, privacy and bilingual UI tests. Measure waits with the simulator.
D. Run one fresh release gate on the final commit. Publish only reviewed test-account captures and the paired index on the orphan screenshot branch.

### Part A — review regressions

Reproduced all seven issues. Normal bilingual edits now use independent contact and topic checks.
The wait for tags only affects new searches. Generation releases database locks, checks the grant,
facts and revisions again and logs only usage metadata. Edited translations require approval.
Reported pages are visible on authorized case detail only and evidence access is audited.
One isolated onboarding consumed three questions, one page generation and one tag job.
Proposed separate global request limits are 2,000, 1,000 and 500 respectively, with 80% warnings.
A page generation counts as one job including its review. Fake translation uses a small fixture dictionary.

The initial check caught missing flow mappings. With those fixed, fresh make check passed with 1,015
backend tests, 97% overall backend coverage and 567 mobile tests. All 22 Playwright tests passed.
Under low host memory both profile flows initially timed out at the last scroll. Added intermediate
partner section assertions and both languages passed. Used the documented low-memory option.

### Review screens checkpoint, 25 December 2026

Fresh make check passed (1,015 backend and 567 mobile tests), plus 22 Playwright tests.
Both profile, notice and partner-break languages and the resumed questions flow passed across
targeted runs. A black emulator display required a cold start. Longer approved pages exposed
a hidden waiting message, a missing language substitution and an off-screen break confirmation.
Fixed these and verified both partner runs again. The standalone notice will be replaced by
the promise agreement in the next revision.

Next acceptance criteria and tests

- The approved bilingual bank must cover every smart goal verbatim and return usable prompts
  for slow, unavailable and rejected generation. Compare the packaged data with the approved
  tables and test fallback through the provider boundary and the questions API.
- Verify atomic agreement, resumption, no Spark grant and activation after answers through
  integration, contract, Jest and bilingual device tests.
- Verify private lines stay hidden, approved summaries, compact cards, accessible person sheets
  and the Close switch through API, Jest and device tests. Check RTL and large text.

### Approved backup questions

Yasser approved all 24 bilingual pairs on 25 December 2026 with one Arabic change,
“متى تشعر بالراحة في الحديث؟”. Each goal has eight alternatives. A stable per-account
starting point varies the bank across people without sending an identifier to the provider.
The local prefetch fallback uses the first approved item for each goal.

### One agreement, 25 December 2026

The promise now records adult confirmation, rules and introductions-2 together. Questions
resume after acceptance. Completion checks all six final answers before activation. Spark
is absent from the promise and settings, with the independent API and records preserved.
The restart screen uses the same details and a back arrow. See decision 0014.

Fresh make check passed with 1,028 backend and 568 mobile tests. All 22 Playwright tests
passed. Maestro passed onboarding, bilingual stop and restart, questions and the bilingual
onboarding screenshots. Reviewed promise, Details, restart and first-question captures.
During testing, fixed two time-sensitive fixtures by tracking live requests by ID and
allowing zero-delay test accounts to respond immediately. No real OpenAI evaluation.

### Profile and member screens, 25 December 2026

The owner headline and language summary share the header. Topics use coloured cards and
questions use dark speech bubbles. Partner introductions fall back to API-authorized lines.
Compact member cards open the full approved profile and Close control in a sheet.

Fresh make check passed (1,028 backend and 571 mobile tests). The six affected Maestro flows
passed, including bilingual profiles and partner breaks, English partner safety and Arabic circle.
Playwright passed 21 of 22 initially. The university pause assertion timed out and passed when
rerun alone. The final release run still needs to confirm the entire suite together.

For MAT-10 after CIR-11, test configurable active and total limits, no-partner priority,
a bounded sweep past the first 200, no occupancy leaks, race protection and preservation of
existing partnerships. Cover bilingual compact cards, plural labels and new requests in Jest
and Maestro and compare uneven supply at limits one and five in the simulator.

## CIR-11 on 25 December

Exchange and day-six regressions reproduced first. Added exchange-first grouping, rechecks, member-only bilingual room context, same-language eligibility and persistent backup choice. The guarded isolated database completed 0019 down and up. The two partner-break fixtures passed individually after updating the backup window and checking the new privacy fields. make test-changed passed. The first check passed backend, mobile and live contract tests but found a missing Maestro flow mapping. See the report for the seed 42 simulation.

## MAT-10 on 25 December

CIR-11 passed fresh make check (1,034 backend and 573 mobile), both circle flows, and 22 Playwright tests. The opt-in admin screenshot test did not run. The Arabic room and English backup captures were reviewed.

Applied the v1.5 delta on top of the promise changes. The owner confirmed one partner introduction at a time, explicit requests and mutual agreement. Tests first reproduced starvation past 200, candidate priority missing and configuration rejecting eight. Migration 0020 passed down and up on the isolated stack. Initial partner check passed with 1,042 backend and 578 mobile tests. Partner and both break flows passed. The second partner flow exposed an incorrect navigation selector and stale Home rooms when the second yes arrived by polling. The corresponding cache test failed before the fix.

## Partner verification and release preparation

The polling regression passed. The English second-partner flow passed after the Home refresh and selector fixes. Home showed the single partner and then equal cards with full language names. Fresh make check passed (1,042 backend, 579 mobile). Playwright ran 22 tests successfully and excluded its opt-in screenshot case. The test-stack registration regression reproduced HTTP 429 at request 21. Only ENVIRONMENT=test gets a larger shared-device registration allowance. The per-address email limit stays in force.

## Release verification on cd30e79

GitHub CI passed. The fresh local release run passed 1,043 backend and 579 mobile tests, live contract, build and 22 Playwright tests. It ran all 22 regular Maestro flows. Twenty passed. The showcase stopped above the visibility control. The Arabic break flow matched the previous test's waiting Sami instead of the approved Omar. Added a scroll beside the navigation example and explicit cancellation for both test accounts after checking the decline. The opt-in evidence flows run separately.

The decline and Arabic break passed together after retiring both requests. The showcase passed the English visibility assertions then timed out above the Arabic chat prompts. Individual emulator swipes took over a minute. Extended the Arabic scroll allowance while retaining the same target and assertions.

The isolated bilingual showcase rerun passed in 30 minutes 21 seconds. All previously failing flows have now passed focused reruns. The next fresh release gate on this tree is authoritative.

## Screenshot review after 1d2955f

Fresh release gate passed on 1d2955f including all 22 Maestro flows and GitHub CI passed. Screenshot review reproduced an undersized answer field, duplicate first partner search row and non-localized circle target. Four targeted assertions failed before the adjustments. Align the approved profile capture at the top and scroll the spoken level choices into view for evidence. A new gate is required for these edits.

The four focused reruns passed, then 226 affected mobile tests passed. After restarting the Android driver and emulator, both profile flows, circle backup and bilingual onboarding screenshots passed together. Reviewed full-width answers, localized circle names, spoken level choices and the two approval states. The additional five-partner evidence setup hit the account sign-in throttle. Use one test sign-in per request in the capture script. No sign-in limits changed.

## New acceptance checks on 476b163

The previous gate was stopped on request. For 4.5c test two memberships, immediate exchange-first offers, second-circle restrictions, queue traversal, cooldowns, account locks, block and privacy in test_circles. Exercise bilingual offers, limits, room titles, Home and Talk in Jest and Maestro. For 4.5d verify saved scopes never widen while loading, pair and group scope intersections, expired membership and rollback to Campus. For onboarding verify a self-declared country can be skipped outside Country, remains private and supports reciprocal matching. The final gate and evidence follow these changes.

## 4.5c two circles

The missing circle_limit regression failed first. Added locked capacity, exchange-first sweeps, immediate fallback, cooldowns and multiple shared-circle departures. Tested downgrade from 0021 with two active seats on an isolated account, verified both records survived with one active, then upgraded. Changing target preserves a room but can prevent refilling it. See matching-simulation for the exchange count tradeoff.

make check passed with 1043 API and 588 mobile tests. Admin passed 22 with one opt-in screenshot case skipped. The new device scenario initially shared a queue with previous flows. Isolated its test cohort by country. Screenshots exposed a clipped joined action and Talk title. Both regression tests failed then passed. After the layout fixes make test-changed passed and people-circle, people-circle-backup and people-second-circle passed together. Reviewed the corrected captures. Full final validation remains pending.

## 4.5d University students

The saved Campus regression reproduced World being selected before membership loaded. Onboarding now keeps either university choice, requires current membership or an explicit different choice, and explains how to verify. Matching checks both scopes at every offer and acceptance. Rollback of 0022 with students rows in preferences and language_waitlist narrowed each to campus. Upgrading again succeeded.

make test-changed and make check passed, including 1053 API and 599 mobile tests. Admin passed. Campus, journey and profile passed. Onboarding initially stopped above Country after the chips wrapped. Scrolling to the choice itself preserved every assertion and the focused onboarding rerun passed. GitHub CI passed for the preceding two-circle commit e3399bd.

## 4.5e acceptance

On bd7484a the optional country work was superseded before commit. Verify mandatory self-declared country, gender, interests and spoken levels at save and completion. Validate the Why taps and words once, with owner-controlled visibility and no AI country input. Keep all date-of-birth barriers and accept just rules and AI notice. Use onboarding, privacy, questions, matching and contract tests plus EN/AR mobile and device checks. Then test three safe sentence starters and fallback, followed by concurrent bilateral break returns and private capacity errors. Validate the final commit with a fresh release gate and bilingual evidence.

## 4.5e A required answers

The missing-country API regression first returned 200. Required answers are checked on saves and completion. A single motivation answer supplies the visibility-controlled Why line and the page. Home country starts Hidden. Migration 0023 passed downgrade and upgrade with isolated fixtures, including conversion of old gender data to unanswered and removal of the attestation. Date of birth eligibility checks remain in place.

Onboarding, questions, profile and the EN/AR evidence flow passed. A keyboard covered the country control. Its regression failed first and passed after dismissal on entry. The recapture passed after ADB recovery and shows both buttons. A check failed only on formatting the untracked prompt. After moving the prompt outside the project, formatting, make check (1060 API and 599 mobile tests) and admin passed. Larger text review remains for final evidence.

## 4.5e B question starters

GitHub CI passed on 5cc808f. The first run exposed obsolete order and provider fixtures. Updated tests passed with all ten changed checks including the live contract and 601 mobile tests. Notice introductions-3 includes cleaned Why words, choices and talk style. Generation has 480 output tokens and a shared three-second timeout with moderation. The real provider was not called. EN and AR restart and swap flows and English onboarding passed. The resumed draft flow initially looked for the first-screen privacy text on the third screen.

The assertion moved to the first question. The focused questions rerun passed, including unfinished input, completion, reopening and undo. The bilingual onboarding capture flow passed.

## 4.5e C bilateral return

Part B passed make check with 1,071 API and 601 mobile tests. Before the capacity fix, 15 partner integration cases failed including the race and restoration regressions. After the fix, 589 integration and 605 mobile tests passed. The Arabic privacy terminology test caught a new key missing the break label. The key was renamed to preserve that check. Returning needs two signals and two available places. An open partner introduction occupies a place, readiness does not. A lost place switches the waiting side privately. Delayed local test replies use the same return service.

Part C passed make check (1,069 API and 605 mobile), both break flows and GitHub CI. The first release gate at 679a75b passed the fresh check, admin and 22 device flows. Arabic circle formation failed. Two earlier waiting test accounts joined an introduction with one of its participants. Give the three Arabic-flow accounts a dedicated country scope to isolate them from the other waiting groups. All steps and assertions remain.

## 4.5e D final verification, 26 December 2026

The isolated Arabic circle rerun and full gate passed on e297cb6. Screenshot review caught the incorrect skip instruction on Why. New English and Arabic regressions failed before the copy fix. After the fix both passed, as did the three affected Maestro flows. ADB stopped responding before the next mobile suite. After emulator recovery the full fresh release gate passed on 669599c. GitHub CI passed on that commit. The PR remains a draft.

The final run passed 1,069 API tests, 607 mobile tests, the live contract, coverage gates, 22 admin tests and 23 of 23 Maestro flows. The optional admin screenshot test was skipped. No real OpenAI evaluation ran. The phase-4-screenshots branch at 04a29e4 contains 54 English and Arabic pairs with an index. See the report for the supplemental runs.
