# Phase 4 report: matching, introductions, circles and rooms

Branch `phase-4`, pull request #1 (draft). Every criterion and its evidence is in
[phase-4-status.md](phase-4-status.md). Decisions: ADRs [0009](decisions/0009-ai-profile-enrichment.md) to
[0013](decisions/0013-navigation-and-people-screens.md). Traceability: [traceability.md](traceability.md#phase-4).

## What works now

- **Questions about you (4.1).** Six questions, each with "Not sure yet". Drafts are saved with a revision number,
  so two devices never overwrite each other. Readiness for matching is computed separately and leaves the account
  status alone. Also built: a "How we match you" screen, the gender question for everyone, a photo visibility
  tier (existing photos stay Hidden) and quiet hours in a sheet.
- **Optional AI help (4.2).** Opt-in, separate and withdrawable. It sends only the three text answers and the
  target language, after scrubbing contact details. It returns tags from fixed lists only. A fake provider is
  used everywhere; OpenAI only with a key, and the key is absent. You can remove any suggestion. Withdrawing
  deletes the tags.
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

## Test results (run in this phase, real numbers)

| Suite                          | Result                                                                                                         |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------- |
| `make check` (fresh, tier 2)   | passed: backend 863, mobile Jest 527 in 45 suites, api-client 37, design-tokens 18, localization 7, scripts 32 |
| Coverage                       | backend 97.40%, mobile 93.2% statements / 90.13% branches; every critical area ≥ 90%                           |
| Backend on two workers (as CI) | `PYTEST_WORKERS=2 make coverage-backend`: 863 passed                                                           |
| `make test-admin` (Playwright) | 22 passed, twice in a row                                                                                      |
| GitHub CI                      | see "CI" below                                                                                                 |

**Not run:**

- **Maestro on the emulator.** The preflight found 2,070 MiB free on the Windows host and needs 3,072. WSL
  holds 14.2 GB, about 9 GB of it file cache. I did not override the check. These flows were not run:
  - the new `people`, `people-not-now` and `people-circle`;
  - the updated `foundation`, `auth-email`, `auth-arabic`, `onboarding`, `campus`, `profile`, `questions`,
    `safety` and `journey` (their home-screen steps changed).
- **`make gate` and `make release-gate`.** They include those flows, so they were not run.
- **The §5.7 visual review on the device** (screenshots, scores, rounds) and the screen gallery in
  `~/heloyu-review/phase-4/`. There are no device screenshots and no final scores. The in-app gallery
  (`/people-states`) exists and is tested in Jest.
- **The OpenAI evaluation.** There is no `OPENAI_API_KEY`.

**One device attempt** got through the preflight: all three People flows stopped at their first step, because a
helper script sent a POST with no body, which Maestro refuses. That is fixed (`6e38428`), but the rerun was refused
for memory again, so the flows themselves are still unverified.

**To free memory for the device run**, do one of these, then run `make test-mobile-e2e` and `make release-gate`:

- close Chrome (about 1 GB), the ChatGPT app (about 0.7 GB) and spare VS Code windows (about 1.5 GB in total);
- or drop the WSL file cache: `sudo sh -c 'echo 3 > /proc/sys/vm/drop_caches'`.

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

- **Weights.** MAT-06 baseline: language 30, level 20, interests 15, availability 15, commitment 10,
  communication 10. Waiting adds at most 3 points over 14 days.
- **Time limits.** Introductions last 48 h. The "Not now" cooldown is 90 days. Two expiries in a row pause you.
- **Circles.** Same exact language, levels at most two steps apart, and every pair must fit. Opens at 3 and
  fills to 5. A strong speaker is preferred, never required. A block inside a circle: the blocker leaves, the
  blocked person stays.
- **AI consent text.** In `packages/localization/src/ai-profile.ts` (EN/AR).
- **Arabic copy.** [phase-4-arabic-review.md](phase-4-arabic-review.md) has every People string, all six
  plural forms, and one open question: the app-wide «حاول مرة أخرى».
- **Admin.** The `switches` permission for operations.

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
