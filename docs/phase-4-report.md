# Phase 4 report: matching, introductions, circles and rooms

Branch `phase-4`, pull request #1 (draft). Every criterion and its evidence is in
[phase-4-status.md](phase-4-status.md). Decisions: ADRs [0009](decisions/0009-ai-profile-enrichment.md) to
[0013](decisions/0013-navigation-and-people-screens.md). Traceability: [traceability.md](traceability.md#phase-4).

## v1.3 verification

[GitHub CI](https://github.com/Yasermammer2026/Heloyu/actions/runs/51633912487) passed on the final code commit f38754b.
The single local release-gate attempt passed formatting and stopped at the prohibited database reset
before backend coverage. The gate did not pass. Both final notice flows and Arabic approval passed on
the emulator. The [review folder](https://github.com/Yasermammer2026/Heloyu/tree/phase-4-screenshots/phase-4-review)
contains 11 pairs of English and Arabic screenshots. Open index.html locally alongside the images.

See [decision 0014](decisions/0014-required-ai-notice.md) for the current introduction rule.
The previous gate results below predate these changes. The current local check stopped at formatting
on the untracked prompt inputs. Formatting passed separately with the inputs outside the project.
The standard integration and release targets require resetting the test database, which this task forbids.
Exchange circles (CIR-11) remain pending. The device evidence covers existing circles.

The fake provider was used throughout. All 25 repository Maestro flows passed across separate runs
on the existing isolated stack. Registration limits, a different partner match and driver connection
failures required retries. There was no clean full device gate. Both larger-text checks passed.
The mobile suite passed 566 tests. The matching isolation test verifies that published and private
pages leave matching inputs and rankings unchanged. GitHub run 51627329300 passed for 35d34ca.

Known limits include automatic translation refresh after edits, complete factual review of generated
profiles, and exhaustive negative testing of every provider and viewer path. A stale translation falls
back to the last approved current language. The brief-answer hint lasts for the current flow.
The owner can reopen a relevant question to add detail to a sparse draft.
Review the [proposed bank](personality-questions-draft.md), [question examples](phase-4-question-samples.md)
and [profile examples](phase-4-profile-samples.md) before approving a change to the fallback.

## What works now

- **Questions about you (4.1).** Six questions, each with "Not sure yet". Drafts are saved with a revision number,
  so two devices never overwrite each other. Readiness for matching is computed separately and leaves the account
  status alone. Also built: a "How we match you" screen, the gender question for everyone, a photo visibility
  tier (existing photos stay Hidden) and quiet hours in a sheet.
- **AI notice (4.2).** New introductions require the current notice. People may defer or stop.
  Existing relationships remain available. Only approved profile sections can appear to eligible viewers.
  We used the fake provider for testing. Real provider quality remains unverified.
- **Matching engine (4.3).** Two-way hard filters first, then the MAT-06 weights. It handles real time zones
  and daylight saving, scores "not sure" answers neutrally and ranks dialects below exact matches. Results are
  reproducible. It explains matches with shared facts only, caches in Redis and rechecks in PostgreSQL. A
  seeded simulator report is in [matching-simulation.md](matching-simulation.md).
- **Partner introductions (4.4).** One state machine, and the first yes is never visible. Introductions
  expire after 48 h by server time. "Not now" starts a cooldown, and two expiries pause you gently. "Nobody
  fits yet" appears only when true, with choices that could help. Blocks cascade in the same transaction. One
  content-free e-mail goes out after quiet hours.
- **Circles (4.5).** Every pair is checked. A circle opens at three yeses and fills seat by seat to five. When
  two people race for the last seat, exactly one joins.
- **Rooms (4.6).** A room is created with the final yes. It has hellos and curated EN/AR opening questions,
  plus mute, leave, report (the report says where it happened) and block. Close is granted per person. Local
  time shows only when both people choose to show it. Outsiders get 404 everywhere. There are no messages yet:
  that is Phase 5.
- **The app.** A floating People / Talk / Explore bar. The People home leads with what is next. Also built:
  finding, the introduction, it's a yes, your hello, the room, "Your call", Talk and Explore, in English and
  Arabic. A development-only gallery shows all 29 states.
- **Admin (4.7).** A Matching page with aggregates only: groups of 1 to 4 are hidden and test people are left
  out. Pause switches for matching and AI help are audited. A new `switches` permission is proposed for
  operations and administrators.
- **Test people (4.8).** Twelve fictional people who meet only your own local account and answer by
  themselves.

### Try it alone in five minutes

On your machine, with `make up` running and your dev app signed in:

```bash
make migrate                                 # the dev database is at 0008; this adds 0009 to 0013 (additive)
make test-people EMAIL=<your local account>  # adds twelve test people; they start matching at once
```

Then, in the app:

1. Finish the questions if asked.
2. Choose **Partner** or **Circle**, then **Start looking**.
3. Within seconds an introduction arrives, with a "Test" label. Say yes; most test people say yes too, and
   the room opens.
4. Try mute, leave, report and block from "Your call".

To clean up, run `make test-people-remove`. It shows what it will remove and asks for "yes". It removes only
the test people and what exists because of them.

I did not run `make test-people` on your development data, as the brief asked.

## Historical test results before v1.3

| Suite                          | Result                                                                                                         |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------- |
| `make check` (fresh, tier 2)   | passed: backend 863, mobile Jest 527 in 45 suites, api-client 37, design-tokens 18, localization 7, scripts 32 |
| Coverage                       | backend 97.40%, mobile 93.2% statements / 90.13% branches; every critical area ≥ 90%                           |
| Backend on two workers (as CI) | `PYTEST_WORKERS=2 make coverage-backend`: 863 passed                                                           |
| `make test-admin` (Playwright) | 22 passed, twice in a row                                                                                      |
| GitHub CI                      | see "CI" below                                                                                                 |

**Device run and release gate (added 2026-12-23, after you freed memory):**

- ✅ `make release-gate`, fresh, about 56 min, on `7edce4a`: `make check` (backend 863, mobile 530),
  Playwright 22, and **all 14 Maestro flows passed**, including the new `people`, `people-not-now`,
  `people-circle` and `questions`.
- The first device runs found real bugs, now fixed with regression tests:
  - Arabic counts used the wrong plural on phones («3 شخص»): the phone's JavaScript engine lacked plural
    rules. A small JS polyfill fixes it;
  - the introduction hid "you can help each other with your languages" (and the close-dialect note)
    whenever something else was shared;
  - "Not now" / "Say hello" (and the questions' buttons) were squeezed to half width, cutting "Say hello";
  - the top of the two avatars on the introduction was clipped.
    The other failures were in the test scripts, not the app. Details in `phase-4-status.md`.

**Not run:**

- **The §5.7 visual review on the device** (scored screenshots, rounds) and the gallery in
  `~/heloyu-review/phase-4/`. The in-app gallery (`/people-states`) exists and is tested in Jest.
- **The OpenAI evaluation.** Real provider checks were not run.

**Times before and after slice 4.0:**

- `make check`: 5 min 23 s → 2 min 27–41 s (at the time).
- Backend integration: 3 min 24 s → 1 min 20 s (four workers).
- The suite has since grown (backend 559 → 863 tests). Today the backend part of `make check` takes about
  8 min on this machine, and the whole check about 8 min 15 s, because the integration suite now has three
  times as many tests.
- Maestro flows now sign in through a ready-account helper instead of repeating sign-up and onboarding. For
  `profile` and `safety` this was measured earlier in the phase: `profile` took 2 min 21 s and `safety`
  2 min 48 s.

### CI

Python failed on GitHub for `994dbef` and `feef14e`. Two causes, both fixed in `e75e2b8`:

- **A real bug.** "Nobody fits yet" could be wrong for up to two minutes, because an empty search was cached.
  My local runs hid it: a leftover test worker ran the matching pass.
- **Test isolation.** GitHub runs two test workers. Leftover waiting people crowded later tests' pairs out of
  the top 50.

I checked the jobs through GitHub's public API; there was no token to read the logs.

## What I changed from the brief, and why

- **Navigation.** ADR 0013 replaces ADR 0008's "no tab bar" line, because V3 shows the floating bar.
- **Admin permissions.** The `switches` permission went to operations rather than to administrators only:
  operations already open and close matching per language. Proposed, in ADR 0007.
- **V3 features left out.** "Talk now", "Read", free counts, unread badges, voice notes, translation, calls and
  invented times were not built, so they are not shown. Talk and Explore say plainly what is coming.
- **Matching pass.** It searches only people who are waiting, filtered in SQL before the 2,000 limit. A popular
  language would otherwise hide people.
- **Four bugs found and fixed:**
  - the e-mail ignored default quiet hours when the settings row was missing;
  - two devices asking at the same moment broke the whole transaction;
  - an auto-start animation ignored reduce-motion on the first frame;
  - the "nobody fits" cache, above.

## Decisions for you to approve

All are settings or constants, marked **proposed** in the ADRs.

- **Weights.** MAT-06 baseline: language 30, level 20, interests 20, availability 5, commitment 10,
  communication 15. Waiting adds at most 3 points over 14 days.
- **Time limits.** Introductions last 48 h. The "Not now" cooldown is 90 days. Two expiries in a row pause you.
- **Circles.** Same exact language, levels at most two steps apart, and every pair must fit. Opens at 3 and
  fills to 5. A strong speaker is preferred, never required. A block inside a circle: the blocker leaves, the
  blocked person stays.
- **AI notice text.** In `packages/localization/src/ai-profile.ts` (EN/AR).
- **Arabic copy.** [phase-4-arabic-review.md](phase-4-arabic-review.md) has every People string, all six
  plural forms, and one open question: the app-wide «حاول مرة أخرى».
- **Admin.** The `switches` permission for operations.
- **Partner break (CIR-10), proposed details.** The owner set the rules that either person may meet
  someone new, breaks repeat, the partner sees the break, the limit is 1 and the cap is 5. These details
  are mine:
  - The place moves to the earliest active partnership only when the one that held it stops being
    active. A return never takes the place back from a newer partnership.
  - When a break ends and a person is back at the limit, their waiting or paused search is cancelled.
    An open introduction still completes.
  - Asking for a partner at the limit returns 409 `partner_active`. At the cap it returns 409
    `partners_full`. Resuming a paused search follows the same rule.
  - `POST /v1/me/partnership/end` with more than one partnership needs a `room_id`. Otherwise it returns
    409 `several_partnerships` and never guesses.
  - The app shows at most five partner rooms, active ones first. Rooms on a break are listed below them
    in quieter type.
  - Due introduction e-mails allow a 5 s clock step, so one can go up to 5 s before quiet hours end.

## Before real users

- **Phase 5 messaging.** Rooms open with hellos and questions but no messages yet.
- **Legal review.** Privacy notice, AI processing, retention periods and the age gate. No GDPR claim is made.
- **OpenAI.** Data-processing terms, regional storage, and a capped evaluation with synthetic data once a key
  exists.
- **Production settings.** Turn on `MATCHING_ENABLED` and set the e-mail sender.

## The two screens I think are weakest

I couldn't score them on the device. From the code and the Jest renders:

- **Explore:** mostly a promise of what is coming.
- **The circle room while it forms:** "2 of 3 said yes" is clear, but the screen is plain.

Both need the device review before you judge them.

## Three suggestions for Phase 5

1. **Messages in rooms first**, on the tables already prepared, with report and block on every message.
2. **Push notifications** that carry no content, respecting quiet hours like the e-mail. Today the e-mail is
   the only nudge.
3. **A gentle "how is it going?"** after the first week in a room, to feed the matching weights with real
   outcomes instead of guesses.

## v1.3 pilot comparison

The new weights alone matched the same numbers as before. Mean availability overlap fell from 62% to 56% at 1,000 people before the proficiency filter. With one in ten synthetic speakers set to B2, the new rule reduced matches from 58 to 56 in 100, 216 to 198 in 400 and 564 to 510 in 1,000. The 90th percentile among matched people stayed at seven days or less. This excludes people who never matched. The assumed level distribution needs pilot data.

## Required review before enabling introductions

Keep `MATCHING_ENABLED` off in production pending qualified legal review. These questions remain open.

- Can agreement be freely given when introductions require AI processing? If relying on contractual necessity, show the reviewer the working structured-only matching path and assess whether any realistic less intrusive approach would work.
- What separate basis and safeguards would cover sensitive details people type despite the English and Arabic warnings to omit health, religion and similar information? Do not assume contractual necessity covers this.
- Complete and review a data protection impact assessment, including withdrawal, deletion and third-party processing.
- Review OpenAI’s data processing agreement, storage region and possible monitoring log retention of up to 30 days.

### Decisions for the owner

Review the proposed question bank and bilingual samples before replacing existing fallback questions.
Review the language-level tradeoff in the simulation and the fake-provider page examples.
Decide whether opening the page should trigger drafting and how to handle stale translations after edits.

## Exchange trial on 25 December

The simulator used seed 42, uneven arrivals over 14 days, 21 daily passes, immediate acceptance and groups of three. It excludes later seat fills and departures. Mean wait in days covers matched people only.

| People | Previous matched | Previous mean | Exchange first matched | New mean | Used backup | Waited at least seven days |
| ------ | ---------------- | ------------- | ---------------------- | -------- | ----------- | -------------------------- |
| 100    | 93               | 0.55          | 93                     | 3.20     | 27          | 26                         |
| 400    | 390              | 0.19          | 393                    | 3.71     | 171         | 160                        |
| 1000   | 996              | 0.09          | 996                    | 3.46     | 447         | 384                        |

The same-language circle is now available without waiting.

## Partner capacity

Set PARTNER_LIMIT in the API and worker environment and restart both. The default is five. A decrease retains every existing room. An open introduction occupies one place. A break frees a place for both people until both agree to return and both have room. There is no total limit.

The partner flow with a second explicit request and both bilingual break flows passed on the emulator. No real OpenAI evaluation has been run. Production matching remains subject to the legal review already recorded.

The first full release attempt on cd30e79 passed the non-device stages and 20 of 22 regular Android flows. Two flows required a rerun together with the preceding decline scenario. GitHub CI passed that commit independently.

The two failed scenarios passed targeted verification after fixing test isolation and allowing for emulator scroll latency. No assertion was removed. Use the final gate log for the combined run.

The combined gate on 1d2955f passed 22 of 22 Android flows, 1,043 backend and 579 mobile tests, 22 admin tests and live contract. GitHub CI passed. Subsequent visual review prompted text and layout corrections, requiring fresh verification.

Bilingual review confirmed the onboarding answer field now uses the full width and the approved profile header and spoken-level choices are visible. The Android virtual device needed a restart after a driver timeout. Screenshot evidence is maintained separately on phase-4-screenshots.

## Additional legal questions for review

- Is the server-checked date of birth sufficient age assurance without a separate attestation in each intended jurisdiction?
- May gender be a required matching question with a “Rather not say” answer, restricted to comfort filtering and never shown?

### Fixed examples for Yasser to review

The approved bank remains unchanged in both languages. The conversation style examples describe personality but miss specific actions such as breaking the ice, recovering a word or showing attention. Broad topics such as food and family recipes do not name a recipe, film, book or song, or answer the questions about a walk, curiosity or another person's day. Patience, humour and gentle correction describe a partner but do not explain how to share turns, plan a conversation or choose a topic. These examples remain limited to the bank.

## Final results on 26 December 2026

The fresh release gate and GitHub CI passed on 669599c. The gate passed 1,069 API tests, 607 mobile tests, the contract and coverage checks, 22 admin tests and all 23 Maestro flows. The opt-in admin screenshot test was skipped. Real OpenAI quality, response time and token use were not measured. Provider tests used the fake or mocked interface. The open legal questions above remain for review.

An earlier gate exposed overlapping circle fixtures. A dedicated country scope fixed the Arabic test. Review then exposed a skip instruction on required Why answers. Both languages now ask for one to three reasons and at least one word. A later gate timed out before Maestro when ADB stopped responding. The complete rerun passed after restarting the emulator.

The separate phase-4-screenshots branch at 04a29e4 contains 108 Android PNGs in 54 pairs and a side-by-side index. The earlier Arabic circle capture shows both member cards before scrolling. The other captures use the final code. The retired Home path after declining the old notice no longer exists. Loading, outage and restriction views used isolated test fixtures. An interrupted evidence run and duplicate acceptance in two temporary account scripts were retried successfully after recovery and setup correction.

At 360 by 672 logical pixels and 125% text, four standard scripts initially missed offscreen controls or tapped the navigation bar. Supplemental copies with explicit scrolling passed both break flows, the Arabic notice and bilingual onboarding. The English notice passed directly. Long screens require scrolling. Original display settings were restored.
