# Phase 3 status (living document)

Updated as each slice lands. Plan: `~/.claude/plans/…phase-eager-whistle…md` (approved 2026-12-19).
Scope: Phase 3.2–3.9 of `Doc/requirements.md` §15. Phase 3.1 (design system) is complete (commit `b3fad89`).

Legend: ✅ done and tested · 🟡 partial (see notes) · ⏳ not started · ⛔ blocked (needs a decision or credentials)

## Milestones

| Milestone                            | Status | Requirements                                   | Notes                    |
| ------------------------------------ | ------ | ---------------------------------------------- | ------------------------ |
| 3.1 Design system                    | ✅     | UX-02, UX-03, UX-05–07, NFR-05                 | Committed `b3fad89`      |
| 3.2 Auth and account lifecycle       | ✅     | ACC-01, ACC-02, ARC-07, SAF-04, SAF-07, SAF-10 | ADR 0001                 |
| 3.3 Language catalogue               | ✅     | LAN-01–04, ACC-03                              | ADR 0002                 |
| 3.4 Onboarding and preferences       | ✅     | ACC-03–06, ACC-09                              | V3 pp. 4–7               |
| 3.5 Campus Connect                   | ✅     | ACC-07, LAN-05, SAF-05, ADM-02                 | V3 p. 8; ADR 0003        |
| 3.6 Profile, settings and privacy    | ✅     | ACC-10–12, SAF-06, ARC-06, DATA-01, DATA-04    | V3 p. 27; ADR 0004, 0005 |
| 3.7 Safety and consent               | ✅     | SAF-01–04, SAF-07, SAF-08, DATA-03, ARC-08     | V3 p. 19, 27; ADR 0006   |
| 3.8 Administration                   | ✅     | ADM-01–03, LAN-03 (notice), SAF-10             | ADR 0007                 |
| 3.9 Final integration and acceptance | ✅     | REL-01, REL-06/07 (part)                       | Release gate 2026-12-21  |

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
12. Mobile: V3 p. 3 welcome; `auth/callback` and `+not-found` routes hand the OAuth return link and unknown links to the entry gate (found during the real Google check, where the return link showed Expo Router's unmatched-route page; regression tests in `src/__tests__/routes/links.test.tsx`); email sign-up, code, sign-in, reset and eligibility screens in EN/AR; Google and Apple buttons appear only when the API lists them (`GET /v1/auth/options`). ✅ (RNTL; Maestro EN and AR; screenshots `~/heloyu-review/phase-3.2/`)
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

## 3.3 Language catalogue

The picking UI is part of onboarding (3.4, V3 p. 4). This slice is the data, the API and the client.

### Acceptance criteria

1. The catalogue holds languages and dialects with BCP 47 codes, native and display names (EN/AR), script, direction, dialect parent, level scale, and separate interface, matching and AI flags. ✅
2. Nothing in code or schema limits the number of languages: a new row with only an English name, or only a native name, is searchable and named with a fallback. ✅ (`test_new_languages_need_no_code_change…`)
3. Search finds any name in any locale or script and ignores case, accents, Arabic short vowels, hamza seats, ta marbuta, alef maqsura, Persian letter forms and tatweel. Whole-name matches come first and dialects follow their language. LIKE wildcards in a query are literal. ✅ (13 search cases, unit and integration)
4. English and Arabic are open and interface-localised; every other entry starts on the waiting list; nothing claims AI support. ✅
5. Joining a waiting list requires explicit contact permission, recorded as a `waitlist_contact` consent per entry. Updating keeps it; leaving withdraws it and keeps the record. ✅
6. Open languages, closed languages, Campus scope without a membership, a missing permission, unknown levels, scopes or formats, and an offered language that is unknown or the same as the target are all refused with named errors. ✅
7. Only the signed-in owner sees or changes their waiting lists; signed-out calls get 401. Simultaneous joins leave one entry and one consent; a lost race is retried once and then reported as 409. ✅
8. Catalogue reads (120 per minute per address) and waitlist writes (30 per hour per account) are rate-limited. ✅
9. Deleting an account removes its waiting lists; a language with waiting lists cannot be deleted (only unlisted). ✅

### Endpoints

| Method and path                               | Purpose                                                                   |
| --------------------------------------------- | ------------------------------------------------------------------------- |
| `GET /v1/languages?q=&locale=&limit=&offset=` | Public search or full listing, ranked, paged (`next_offset`)              |
| `GET /v1/languages/{code}?locale=`            | Public: one language with its dialects (code in any letter case)          |
| `GET /v1/me/waitlists`                        | The signed-in person's waiting lists, named in their app language         |
| `PUT /v1/me/waitlists/{code}/{format}`        | Join (201) or update (200); body: level, scope, offered language, consent |
| `DELETE /v1/me/waitlists/{code}/{format}`     | Leave (204, also when not on it) and withdraw the contact permission      |

### Migrations

- `0002`: tables `languages`, `language_names`, `language_waitlist`; seeds 41 languages and 9 Arabic varieties with EN, AR and native names plus aliases. A new integration test runs every migration up, down to base, and up again on a scratch `_test` database (`test_every_migration_downgrades_and_upgrades_again`). Applied to the dev database with `make migrate` (additive).

### Tests (2026-12-19, all executed)

- **Milestone gate `make gate` (tier 3, fresh): passed in 11 min 5 s**: `make check` (backend 262 tests, mobile 237, packages, lint, types, coverage gates), admin Playwright 11 passed, Maestro 5/5 flows in 8 min 48 s. Dev app data unchanged before and after (`dev-fingerprint-3.3-before-gate.txt`, `-after-gate.txt`).
- `make check` (tier 2, fresh) passed: backend 260 tests, coverage 99.13%; mobile 237; api-client 19 unit (including a contract check that now follows lists and nullable objects) and 3 live (search in Arabic, join and leave a waiting list against the running test API).
- Critical coverage gate extended with "waiting lists and contact consent" (`modules/languages/service.py`, `router.py`).
- Found by tests: SQLAlchemy `Result` objects passed to `dict()` are read as mappings (fixed); NFKD split Hangul syllables into jamo in search keys (recomposed with NFC).

## 3.4 Onboarding and preferences

V3 pp. 4–7: languages and level, "You" chat, rhythm, promise. The server holds every answer, so onboarding resumes on any device at the first unanswered step.

### Acceptance criteria

1. A new adult account (status `onboarding`) is sent to onboarding and cannot reach the rest of the app; an active account cannot go back into onboarding or the age check. ✅ (route-gate tests)
2. Languages (p. 4): one to five languages to speak, one active, each with a level (A1–C2 or "not sure yet"), and one to ten spoken languages. Unknown, duplicate or overlapping languages are refused. Search reaches the whole catalogue. A waiting-list language explains itself and joins the list only with an explicit tick, recorded as consent. ✅
3. You (p. 5): one question at a time. Only the name is required (≤ 40); home region (≤ 60, broad), days, why (≤ 140) and three words are optional and can be skipped or edited by tapping an answer. Hidden or bidi control characters are refused; ZWNJ/ZWJ (needed in Arabic and Persian) are allowed. ✅
4. Rhythm (p. 6): topics (optional), at least one way to talk and one format, "comfortable with", usually-free times, and scope. The device time zone is sent and validated as IANA. Campus is refused (409) without a verified university and the app explains why. Country requires a self-declared home country (ISO 3166, CLDR names in EN/AR), never location. ✅
5. Gender is asked only when "Comfortable with" is Women or Men, is optional, is stored Hidden on the profile, and is cleared when the person returns to Anyone. ✅
6. Promise (p. 7): entering needs the 18+ confirmation and the current community-rules version; Spark is off unless switched on (never a condition of use). Completing records consents (`adult_attestation`, `community_rules`, optional `ai_assist`), sets the account active and writes an audit event. Repeats, missing steps and outdated rules are refused with named errors. ✅
7. Kill the app mid-flow: the saved steps survive and the flow resumes on the first unanswered step. ✅ (Maestro `onboarding`, route tests)
8. Nothing optional is required: no photo, location, microphone, camera, university or AI. ✅ (minimal-path integration test and Maestro `auth-email` / `auth-arabic`)
9. Only the signed-in owner reads or writes their onboarding; accounts still before the age check get 403 `eligibility_required`; writes are rate-limited (120 per hour per account). ✅
10. English and Arabic: all strings translated (type-checked shape), layout mirrored, Arabic names and answers kept as typed. ✅

### Endpoints

| Method and path                   | Purpose                                                              |
| --------------------------------- | -------------------------------------------------------------------- |
| `GET /v1/me/onboarding`           | Saved answers and the next step                                      |
| `PUT /v1/me/languages`            | Languages to speak (levels, active one) and spoken languages         |
| `PUT /v1/me/profile`              | Name and the optional "You" answers                                  |
| `PUT /v1/me/preferences`          | Topics, ways, formats, comfort, gender, free times, scope, time zone |
| `POST /v1/me/onboarding/complete` | 18+ confirmation, rules version, Spark choice → account active       |
| `GET /v1/interests?locale=`       | Public: topic list in the app language                               |
| `GET /v1/countries?locale=`       | Public: CLDR country names, sorted for the locale                    |

### Migrations

- `0003`: `profiles`, `user_languages` (partial unique index: one active language per person), `interests` and `interest_names` (15 topics seeded in EN/AR), `user_interests`, `preferences` (array checks: at least one way and one format). Covered by the up/down/up migration test. Applied to dev with `make migrate` (additive); the dev API image was rebuilt (`make up`) for the new `babel` dependency.

### Design refinements (pre-authorised accessibility changes)

- Switch off-track and control outlines raised to ≥ 3:1 non-text contrast: new token `palette.taupe #89857A` (3.03–3.4:1 on white, paper, sand and lilac mist; the white thumb on it is 3.68:1), used as `color.switchOff` and the new `color.controlBorder` (chips, bubble options, text fields, language cards). Contrast pairs are asserted in the token tests. Before/after: `~/heloyu-review/phase-3.4/contrast/before-controls-en.png`, `after-controls-en.png`.
- Partner icon: two overlapping rings (`PartnerRings`), as in V3, replacing the infinity glyph.

### Deviations from V3, documented

- The photo question on p. 5 moves to profile (3.6) with the media pipeline: no upload path exists yet, and a photo is optional.
- Frequency (how often to talk) is asked in settings (3.6), not in onboarding: it is not on V3 pp. 4–7's required path.
- An optional "And you?" gender row appears under "Comfortable with" only for Women/Men, because matching on that preference needs it (decision of 2026-12-18).
- The featured language cards depend on the interface language (Arabic speakers see English first); the rest of the catalogue is one search away. More topics sit behind "More" to keep p. 6's density.

### Tests

- Backend: 13 unit (text cleaning, bidi controls, CLDR countries) and the onboarding integration suite (journey, minimal path, resume, Arabic names, validation, Campus 409, Country scope, gender minimisation, promise rules, permissions, isolation, rate limit, cascade delete). New critical-coverage group "profiles, onboarding and consent": 100% lines, 98.5% branches.
- Mobile: 22 screen tests (EN/AR, validation, waiting-list consent, search, edits, Campus and Country sheets, gender, promise, failures, retry) and route tests for resume and gating.
- Maestro: new `onboarding` (waiting list with consent, kill and resume, edit, topics, Country, Spark, 18+, stays on home after relaunch); `auth-email` and `auth-arabic` now complete onboarding with only required answers.
- Found on the emulator (Maestro): the "You" composer stayed under the keyboard, because Android apps are edge-to-edge and the window no longer resizes; `Screen` now pads for the keyboard on both platforms (Expo keyboard-handling guide), which also helps the auth forms. The language pill laid out right-to-left when the native name was Arabic and showed "—" for "not sure yet"; it now renders the native name as its own run and names the level.
- **Milestone gate `make gate` (tier 3, fresh), shared with 3.5: passed in 23 min 45 s** on 2026-12-20: `make check` (backend 361 tests, mobile 291, packages, lint, types, coverage gates), admin Playwright 11 passed, Maestro 7/7 flows (foundation, auth-arabic, auth-email, design-system, language-switch, campus, onboarding) in 19 min 55 s. Dev app data unchanged (`dev-fingerprint-3.5-before-gate3.txt`, `-after-gate3.txt`).
- Earlier gate runs failed and were fixed before this one: (1) a waiting-list order that depended on the clock (now ordered by catalogue order, with a regression test) and a showcase test timing out under load; (2) two device bugs, described in 3.5, and one mobile test that timed out under the parallel load of `make check` (RNTL's async timeout is now 5 s for every suite; no assertion changed).
- Found by tests: editing an earlier chat answer jumped to the next unanswered question instead of back to where the person was (fixed); language radios announced "selected" instead of "checked" (fixed).

## 3.5 Campus Connect

Requirements: ACC-07, LAN-05 (invites and attribution), SAF-05, ADM-02 (university part). Design: V3 p. 3 ("Student?") and p. 8. Decision: [ADR 0003](decisions/0003-campus-connect.md).

### Acceptance criteria

1. A university address is recognised as it is typed (most specific domain wins; paused universities are not offered); an unknown domain says so and cannot request a code. ✅ (integration, RNTL, Maestro `campus`)
2. A six-digit code goes to the university address (Mailpit in dev and test), lasts 10 minutes, allows 5 attempts, and is stored only as an HMAC in Redis. Wrong, expired and exhausted codes are refused with distinct, non-revealing errors. ✅ (integration)
3. Verifying creates a membership for 365 days with the address stored only as a keyed hash; one active membership per person and per address (`email_in_use`); re-verifying replaces the old one. ✅ (integration, partial unique indexes)
4. Campus scope is allowed only with an active membership; leaving or expiry removes it from new choices, and the saved scope is never broadened silently. ✅ (integration, rhythm-screen tests)
5. Verified institutional country comes from the university record and is kept apart from the self-declared home country; nothing infers nationality. ✅ (schema and review)
6. Invite links (`heloyu://invite/<slug>`) work before sign-up, are remembered on the device, and are attributed once (first invite wins) without revealing anyone's identity; expired and unknown invites are refused. ✅ (integration, route tests, Maestro)
7. The step is optional: "Skip — join without a university" always works, and onboarding never requires it. Wording describes where someone studies, never identity or safety. ✅ (RNTL, copy review)
8. Only the signed-in, eligible owner can read or change their Campus state; rate limits cover lookups, codes, verification and invite writes. ✅ (integration)
9. EN and AR copy complete; layout mirrors. ✅ (RNTL in AR)

### Endpoints

`GET /v1/universities/match?email=`, `GET /v1/invites/{slug}`, `PUT /v1/me/invite`, `GET /v1/me/campus`, `POST /v1/me/campus/code` (202), `POST /v1/me/campus/verify`, `DELETE /v1/me/campus` (204). Staff commands until the admin screens (3.8): `heloyu.cli add-university`, `add-invite` (audited).

### Migrations

`0004_campus_connect`: `universities`, `university_domains`, `university_invites`, `invite_attributions`, `university_memberships` (no seed data; the test reset seeds the fictional Kestrel University). Applied to dev with `make migrate` (additive).

### Found on the emulator

- While the keyboard was open, the tall sun header left no room below the e-mail field, so the recognised university (and the note) were out of view. The header now compacts while typing (no cap bubble, smaller title) on the e-mail and code screens; V3 p. 8 is unchanged when the keyboard is closed. Regression test in `features/campus/__tests__`.
- Closing the country sheet sometimes left the rhythm step scrolled to the top on Android, hiding the chosen country. The step now brings "Look first" back into view after a pick (`Screen` accepts a `scrollRef`).

### Tests

- Backend: 22 integration (`test_campus.py`) and 11 unit tests; critical-coverage group "campus membership and invites" 98.6% lines, 96.7% branches.
- Mobile: 18 Campus screen tests plus invite-link and gate route tests.
- Maestro: new `campus` (invite link before sign-up → onboarding → university e-mail → Mailpit code → done → home).
- Gate: see 3.4 (shared run, passed).

### Limitations

- University, domain and invite management screens arrive with administration (3.8); the CLI covers it meanwhile.
- Memberships expire after 365 days; there is no renewal reminder yet (notifications are Phase 3.6 preferences only).

## 3.6 Profile, settings and privacy

Requirements: ACC-04 (photo, disclosure), ACC-10, ACC-11 (preference), ACC-12, SAF-06, ARC-06, DATA-01, DATA-04. Design: V3 p. 27. Decisions: [ADR 0004](decisions/0004-profile-visibility.md), [ADR 0005](decisions/0005-private-media.md).

### Acceptance criteria

1. The profile shows each line (home, days, why the language, age, three words, university) with who sees it; tapping the eye opens a radio choice (Hidden, Matches, Close) that saves at once and rolls back on failure. Defaults: home, why, three words and university Matches; days Close; age Hidden. ✅ (unit policy matrix, integration, RNTL, Maestro `profile`)
2. Visibility is enforced server-side by one policy; no other person can read any line in Phase 3; a block hides everything. The owner's preview ("as a match", "as someone close") is produced by the same policy. ✅ (unit, integration)
3. Settings (p. 27): pause matching, Spark (a revocable consent with audit, never a condition), quiet hours, larger text (applied across the app at once), five notification choices (stored only), how often, where I look (Campus needs a membership, Country needs a home country), app language (saved to the account), university, rules and privacy. Partial saves; invalid input 422; owner-only. ✅ (integration, RNTL, Maestro)
4. Optional photo: picked with the system picker, uploaded through the API (≤ 5 MB, JPEG/PNG/WebP, ≤ 40 MP), re-encoded to WebP without metadata (no GPS), stored privately, served only to the owner with `no-store`; replacing or removing deletes the old object; a failed save leaves no stored object. ✅ (unit, integration against SeaweedFS, RNTL; live client round trip)
5. EN and AR copy complete; layout mirrors. ✅ (RNTL in AR; screenshots)

### Endpoints

`GET /v1/me/profile`, `PUT /v1/me/visibility/{field}`, `GET /v1/me/profile/preview?as=match|close`, `GET /v1/me/settings`, `PATCH /v1/me/settings`, `PUT /v1/me/photo` (multipart), `GET /v1/me/photo`, `DELETE /v1/me/photo` (204).

### Migrations

`0005_profile_visibility_and_settings` (`profile_field_visibility`, `user_settings`) and `0006_media_objects` (`media_objects`, one current profile photo per person). Applied to dev with `make migrate` (additive).

### Infrastructure

- Test stack: `s3-test` (SeaweedFS 4.58, in memory, test-only credentials, `TEST_S3_PORT` 18333, bucket `heloyu-test`); integration tests refuse to start unless the S3 target passes `guard_s3` (local, test port, bucket ending in `-test`).
- Dev stack: the API and worker get `S3_*` from `.env` and wait for `s3`.
- Backend dependencies: Pillow, boto3, python-multipart (dev: boto3 type stubs).

### Found on the emulator

- The profile header was pinned, leaving little room for the settings below it; it now scrolls with the content (`Screen scrollHeader`), keeping a fixed status-bar band.
- The Maestro flow first failed because "Larger text" was below the fold; it now scrolls to each control.

### Deviations from V3, documented

- No "ID verification" row: identity verification (ACC-08) is out of Phase 3.
- "Three words" defaults to Matches (V3's demo shows Close): the same default as the other self-descriptions, so a match sees how someone describes themself.
- Quiet-hour times are stored (22:00–08:00) but not yet editable in the app; the switch is.
- Blocked, Privacy and consents, Download my data, Contact support and Delete account rows were added in 3.7 (below the settings rows, Delete account in the danger colour).

### Tests

- Backend: 20 policy unit tests, 15 media unit tests, 14 profile/settings and 10 photo integration tests; critical-coverage group "profiles, visibility, settings and consent" (now including `modules/media/`).
- Mobile: 19 profile screen tests (lines, sheets, settings, photo add/cancel/refuse/remove, Arabic), larger-text and `Screen` tests, route tests.
- `make test-integration` 2026-12-20: 241 passed (fresh), live client 3/3. `make check` 2026-12-20: passed (backend 425, mobile 313, api-client 24), dev data unchanged; files changed during the run, so no stamp.
- Maestro: `profile` (now also opens the photo sheet) and `screenshots-profile`: see the gate below.

### Limitations

- Notification preferences are stored only (no push in Phase 3); quiet hours are honoured by later delivery.
- Photos are visible to nobody but their owner until relationships exist (Phase 4).
- Production storage needs a hosted S3-compatible bucket (DEC-04, a cost decision); none is activated.

## 3.7 Safety and consent

Requirements: SAF-01 (rules linked), SAF-02 (block and report, Phase 3 surfaces), SAF-03, SAF-04 (reports, blocks, support, exports), SAF-07, SAF-08, DATA-03. Design: V3 p. 19 (the "Your call" sheet pattern) and p. 27 (rows). Decision: [ADR 0006](decisions/0006-safety-and-data-lifecycle.md). Retention values are development proposals pending legal review.

### Acceptance criteria

1. Block and unblock: a block is two-way (`is_blocked(a, b)` for later phases), idempotent, audited, never notified; the blocked list shows names (or "Someone" for deleted accounts) with Unblock. Self-blocks are 422, unknown people 404, 60 per hour. ✅ (unit, integration, RNTL; Maestro `safety` pending)
2. Report: one of 11 categories, optional details (≤ 1000), optionally block too. Reports join the subject's open case or open one, raise its severity (threats and possible minors urgent), and never record or reveal the reporter in case events or to the subject. 10 per hour. The reporter sees only received / reviewing / closed. ✅ (unit, integration, RNTL)
3. Case state machine (open → in review → actioned / dismissed → closed, reopen only when no other case is active) with an event per transition; invalid moves 409. Staff decide through these service functions (UI in 3.8). ✅ (unit, integration)
4. Restriction: one active per person; the account immediately loses every product route (403 `account_restricted`), keeps sign-in, refresh, sign-out, `GET /v1/me`, its restriction, one appeal and support; it ends on schedule (checked on `GET /v1/me` and by the hourly sweep) or when an appeal is overturned, restoring the previous status. The app shows only the Restricted screen (reason, message, until when, appeal, support, sign out). ✅ (integration, RNTL, route tests)
5. Consents (SAF-07): full history with version and dates; optional ones (Spark AI help, waiting-list contact) can be withdrawn server-side (Spark switches off with it); core ones (terms, privacy, rules, 18+) are 409 and explain that leaving means deleting the account. AI consent is never a condition. ✅ (integration, RNTL)
6. Export (DATA-03): one pending or ready copy per person, 3 requests a day, built in the background into the private bucket as a zip (`heloyu-data.json` from a declared data inventory, plus the photo); ready for 24 h; downloaded through a one-time link valid 15 minutes, stored only as a hash, no-store, uniform 404 for anything else. ✅ (unit inventory, integration incl. SeaweedFS, live client, RNTL)
7. Deletion: a 14-day cancellable grace period; all sessions end at once (GoTrue global logout plus the denylist); signing in during the grace period shows only the date and "Keep my account". Completion deletes the GoTrue user first (retried if GoTrue is down), then every owned row, report details and restriction messages, and the stored objects; reports and cases about conduct stay without the person's details until their retention ends. ✅ (integration, RNTL; Maestro `safety` pending)
8. Retention sweep (Celery beat, hourly): expires exports, completes due deletions, ends due restrictions, removes closed cases and lifted restrictions 12 months after closure and audit events after 12 months. ✅ (integration)
9. Block and report are reachable without a public directory: a development-only screen creates two fictional people (`POST /v1/dev/fictional-people`, 404 outside development and test, never routed in production; the screen is in `src/dev`, dropped from production bundles). ✅ (integration, route guard tests)
10. EN and AR copy complete, layout mirrored. ✅ (RNTL in AR; screenshots pending)

### Endpoints

`POST /v1/blocks` (204), `DELETE /v1/blocks/{user_id}` (204), `GET /v1/me/blocks`, `POST /v1/reports` (201), `GET /v1/me/reports`, `GET /v1/me/restriction`, `POST /v1/me/appeal` (201), `POST /v1/support` (201), `GET /v1/me/support`, `GET /v1/me/consents`, `POST /v1/me/consents/{kind}/revoke`, `POST /v1/me/export` (202), `GET /v1/me/export`, `POST /v1/me/export/link`, `GET /v1/exports/{token}` (no sign-in; one use), `GET|POST|DELETE /v1/me/deletion`; development only: `POST /v1/dev/fictional-people`.

### Migrations

`0007_safety_and_privacy`: `blocks`, `moderation_cases` (one active case per subject), `reports`, `case_events`, `account_restrictions` (one active per person), `appeals` (one per restriction), `support_requests`, `data_exports` (one pending or ready per person), `account_deletions` (one scheduled per person); `users.is_fictional`. Applied to dev with `make migrate` (additive); dev worker and beat restarted to register `privacy.sweep`.

### Mobile

- `features/safety`: the p. 19 person sheet (Report and Block tiles, a note, one confirm button), report form, blocked list, consents, export, support, delete-account dialog, Restricted and Deletion screens; a query-cache watcher reloads the account on `account_restricted` / `deletion_pending`, so the app moves to the one screen that state allows.
- Routes `(app)/restricted` and `(app)/deletion`; the entry gate and app layout confine those statuses to their screen.
- Profile p. 27: Blocked, Privacy and consents, Download my data, Contact support, Delete account.

### Deviations from V3, documented

- V3 p. 19's sheet has four tiles (Mute, Leave, Report, Block) for a live call; Phase 3 has no calls, so the person sheet offers Report and Block in the same 2×2 tile style (one row).
- The export download opens in the system browser through the one-time link (the app needs no storage permission).

### Tests

- Backend: 12 safety and 9 privacy integration tests (some parametrised), 7 unit tests for policies and the data inventory; critical-coverage groups "safety" (`modules/safety/`) and "privacy" (`modules/privacy/`). `make test-integration` 2026-12-20: 277 passed, 1 failed (a wrong test expectation about when a lifted restriction is removed, fixed); the privacy suite then passed 16/16 against the isolated stack. Dev data unchanged.
- Mobile: 28 safety tests (EN and AR), 3 profile row tests, 6 new route-gate cases.
- Maestro: `safety` (report and block, unblock, consents, export, delete, sign in during grace, keep) and `screenshots-safety` (Arabic) written; first run refused by the preflight (Windows host memory 2.2 GB < 3 GB); both passed later (`safety` in the release gate, `screenshots-safety` on 2026-12-21).

### Limitations

- Restrictions, case decisions and appeal decisions are made by staff in the admin (3.8).
- Evidence attachments (SAF-03 "user-selected evidence") need chat or call content, which arrives with later phases; reports carry text only.
- Mute and Leave belong to calls and rooms (Phase 4+).
- Backups are outside the application (no production deployment yet); their expiry is part of the legal review.

## 3.8 Administration

Requirements: ADM-01, ADM-02, ADM-03 (Phase 3 scope), LAN-03 (waiting-list notice), SAF-10 (staff authorisation and audit). Decision: [ADR 0007](decisions/0007-staff-administration.md); role matrix and mandatory TOTP approved 2026-12-19. V3 has no admin screens: the admin follows the V3 tokens.

### Acceptance criteria

1. Staff accounts are separate from app accounts: a staff identity can't sign in to the app, an app account's address can't become staff (409 `email_in_use`), duplicates are 409 `staff_exists`. ✅ (integration)
2. First sign-in: an e-mailed 6-digit code sets the member's own password (nobody else ever knows it); password sign-in gives only a first-factor session; TOTP enrolment (QR code and key) then verification; every admin route needs `aal2` (401 `mfa_required`); codes can't be replayed; wrong codes 400. ✅ (integration, Playwright EN and AR)
3. The approved role matrix is enforced by the API on every `/admin/v1` route (403 `missing_permission`), tested route by route for every role; the admin menu shows only permitted sections and refused pages explain why. ✅ (unit 31, integration matrix, Playwright per role)
4. No admin response carries DOB, age, gender, Hidden fields, photos, free-text profile answers or reporter identity; account lookup is exact (id or whole e-mail), with no list of people. ✅ (integration key checks)
5. Moderation: case queue by severity, case detail without reporters, state machine moves, restriction from a case (409 `case_mismatch` for another person's case), lift once (409 `already_lifted`), appeals decided by someone other than the restricting moderator (409 `same_reviewer`). ✅ (integration, Playwright)
6. Support requests listed by status and updated; languages opened/closed with waiting-list counts; opening a language e-mails its waiting list once, only with active contact consent, in each person's language. ✅ (integration incl. Mailpit)
7. Universities, domains (normalised; 409 `domain_taken`) and invite links (create, revoke) and pause/resume. ✅ (integration, Playwright)
8. Staff management (administrator only): add (e-mails a password code), change role, disable/enable (sessions revoked), reset another member's TOTP; nobody changes or resets themselves (409 `cannot_change_self`). ✅ (integration, Playwright)
9. Every staff action is audited; the audit log is administrator-only and filterable by action prefix. ✅ (integration, Playwright)
10. The admin keeps tokens only in httpOnly SameSite=Strict cookies on its server (Secure except plain-HTTP loopback); changes are server actions; the proxy renews the access token before it expires. ✅ (Playwright cookie checks)
11. EN and AR, right-to-left layout through logical CSS properties. ✅ (Playwright AR flow)

### Endpoints (`/admin/v1`)

Auth: `POST auth/sign-in`, `auth/mfa/enrol`, `auth/mfa/verify`, `auth/refresh`, `auth/sign-out` (204), `auth/password/forgot` (202), `auth/password/set` (204); `GET me`. Overview: `GET stats`. Accounts: `GET accounts/lookup?email=|id=`. Safety: `GET cases`, `GET cases/{id}`, `POST cases/{id}/move`, `POST accounts/{id}/restriction` (201), `POST restrictions/{id}/lift`, `GET appeals`, `POST appeals/{id}/decision` (204). Support: `GET support`, `PATCH support/{id}`. Catalogue: `GET languages`, `PATCH languages/{code}`, `GET|POST universities`, `PATCH universities/{id}`, `POST universities/{id}/invites`, `POST invites/{id}/revoke`. Staff: `GET|POST staff`, `PATCH staff/{id}`, `POST staff/{id}/reset-mfa` (204). Audit: `GET audit`. CLI: `python -m heloyu.cli create-staff` for the first administrator.

### Migrations

`0008_staff_members_and_waiting_list_notices`: `staff_members` (GoTrue subject, lowercase unique e-mail, role check, active, created_by); `language_waitlist.notified_at`.

### Admin app (`apps/admin`)

Sign-in, TOTP (set-up and verify), password (code and forgot); staff shell with a permission-filtered menu; overview, accounts (lookup, restrict, lift), cases and case detail, appeals, support, languages, universities, staff, audit log. Server components fetch with the member's token; server actions change things and redirect with a translated result. Admin copy lives in the admin app (`src/lib/messages.ts`, EN and AR).

### Found while testing

- The set-password limit counted the client address against the per-address limit (5 an hour). All admin traffic comes from the admin server, so a whole team shared five password set-ups an hour. Regression test first, then split: 5 per staff address, 30 per client address. (Playwright found it.)

### Tests

- Backend: 31 unit tests (role matrix), 8 staff and 12 admin integration tests (the per-role route matrix is parametrised); critical-coverage group "staff" (`modules/staff/`, `modules/admin/`). Staff and admin integration suites 2026-12-20: 20 passed; dev data unchanged.
- API client: 6 admin client tests; every `/admin/` route has a client endpoint (contract test).
- Admin Playwright (`e2e/staff.spec.ts`, 9 tests, plus the 11 foundation tests): 20 passed, 2026-12-20, after fixing the tests' locators, the time budget and the rate-limit defect above; dev data unchanged. Staff are created with the real CLI and fictional reports by a test-only script (`tests/support/admin_e2e.py`), both refusing anything but the test stack.

### Refinements after the screenshots

- The admin now self-hosts V3 type (Figtree and IBM Plex Sans Arabic, SIL OFL, through Fontsource; no requests to Google at runtime); the web font token lists the Arabic family after Figtree, so each script gets its own face.
- Case history shows translated event names; only staff-written resolution notes appear as text.
- Screenshots (EN and AR, test-stack data, TOTP masked): `~/heloyu-review/phase-3.8/`.

### Limitations

- Parallel requests near token expiry may each refresh; GoTrue's refresh-reuse interval tolerates it, without a lock in the admin.
- The admin isn't deployed; production needs network restriction, HTTPS and preferably SSO or passkeys (ADR 0007).
- ADM-02/03 parts that depend on later phases (match queues, circle capacity, funnel, AI usage, feature flags) are not built.

## 3.9 Final integration and acceptance

Requirements: Phase 3 acceptance (Doc/requirements.md §15), REL-01, part of REL-06/07. Traceability: [traceability.md](traceability.md).

### Acceptance journey

- Mobile (`journey.yaml`, Maestro, emulator): invite link → e-mail sign-up and code → onboarding (pp. 4–7) → university e-mail code (p. 8) → Age shown to matches and seen in the match preview (p. 27) → report and block through the p. 19 sheet → data copy ready → account deleted with its grace period. Passed 2026-12-21 (5 min 51 s); dev data unchanged.
- Staff (`apps/admin/e2e/staff.spec.ts`, Playwright): a fictional report reviewed, the account restricted from the case and lifted; per-role access; staff management; audit. Passed (see the release gate below).

### Release gate (fresh, nothing reused)

`make release-gate` on 2026-12-21, tree `fdac424c52` (commit `c4dffc4` plus the CI workflow fix), **passed in 55 min 25 s**:

- `make check` (fresh run): backend 559 tests (coverage 96.9%, every critical group ≥ 90% lines and branches), mobile 351 tests in 31 suites, packages, lint, format, types, admin build.
- Admin Playwright: 20 passed.
- Maestro on the Android emulator: 10/10 flows passed (foundation, auth-arabic, auth-email, profile, journey, safety, design-system, language-switch, campus, onboarding).
- Dev-data fingerprint identical before and after (`dev-fingerprint-3.9-before-release.txt`, `-after-release.txt`, Celery results in Redis db2 excluded).

### Security results (automated; all executed in `make check` / the gates)

| Area                       | Evidence                                                                                                                                                                                                                                                                                    |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Every route has a policy   | `unit/test_route_policies.py`: every route is on an explicit public list or needs a verified session; every staff route needs TOTP (`aal2`) and exactly one role permission (sign-in steps excepted); product and staff sessions never cross. Checked to fail when a route loses its guard. |
| Role matrix (RBAC)         | `unit/staff/test_permissions.py` (31), `integration/test_admin.py::test_every_admin_route_follows_the_approved_matrix` (route × role), Playwright per role                                                                                                                                  |
| Object-level access (IDOR) | photos served only to their owner (`test_photos.py`), exports by one-time hashed link (`test_privacy.py`), blocks/reports/appeals on the caller's own records only (`test_safety.py`), no product route takes another person's id except to block or report them                            |
| Enumeration                | identical answers for known and unknown addresses: app sign-in, registration of a confirmed address, password reset, staff sign-in and staff password codes (`test_auth_flows.py`, `test_staff.py`, Playwright)                                                                             |
| Rate limits                | sign-in, codes, registration, recovery, reports, blocks, support, exports, profile writes, catalogue reads, waiting lists, staff sign-in, TOTP, staff password codes (per address and per client address)                                                                                   |
| Hidden-field leakage       | visibility policy tests (`test_profile_settings.py`, `unit/profiles`), admin responses checked for DOB, gender, Hidden fields, photos and reporter ids (`test_admin.py`), log redaction (`unit/auth/test_logging_and_errors.py`)                                                            |
| Uploads                    | size before reading, decompression bombs, truncated and disguised files refused, EXIF/GPS stripped, re-encoded, private storage (`test_photos.py`, `unit/media`)                                                                                                                            |
| MFA                        | TOTP enrolment and verification required, `aal1` refused on every staff route, replayed and wrong codes refused, resets only by another administrator (`test_staff.py`, Playwright)                                                                                                         |
| Sessions                   | immediate revocation on sign-out, password reset, deletion, restriction and staff disable (`test_auth_flows.py`, `test_staff.py`); admin tokens only in httpOnly SameSite=Strict cookies (Playwright)                                                                                       |
| Development-only surfaces  | fictional people 404 outside development and test (`test_safety.py`), dev routes excluded from production builds (mobile route tests), destructive test commands guarded to the test stack (`unit/test_safety.py`)                                                                          |

Not done: third-party penetration testing, dependency/container vulnerability scanning in CI beyond lockfiles, and an at-rest encryption review for production storage (no production deployment yet).

## External integrations

| Integration                        | Status                                                                                                                                                                                                                                                   |
| ---------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Supabase Auth (GoTrue) self-hosted | **Real**, local containers (dev and test)                                                                                                                                                                                                                |
| Mailpit (dev and test e-mail)      | **Real**, local                                                                                                                                                                                                                                          |
| Google sign-in                     | **Real provider, verified manually 2026-12-19** on the emulator: Google consent → GoTrue callback → `heloyu://auth/callback` → API code exchange (200) → eligibility (200) → sign-out (204) → sign-in again (200). Automated tests use the mock provider |
| Sign in with Apple                 | **Configuration only**: no Apple Developer account                                                                                                                                                                                                       |
| S3-compatible storage (SeaweedFS)  | **Real**, local containers (dev volume; test in memory). No hosted provider                                                                                                                                                                              |
| Resend                             | **Adapter only** (unit-tested with a mock transport); inactive, no verified domain                                                                                                                                                                       |
| External OAuth in automated tests  | **Mock provider** (`keycloak` path in GoTrue)                                                                                                                                                                                                            |

## Decisions

- [ADR 0001](decisions/0001-auth-gotrue-bff.md): GoTrue behind the API (BFF), ES256 with JWKS, Heloyu-sent e-mail, device-bound codes, revocation model.
- [ADR 0002](decisions/0002-language-catalogue.md): BCP 47 catalogue with dialect parents, multi-name search keys, waiting lists with per-entry contact consent.
- [ADR 0003](decisions/0003-campus-connect.md): domain-matched universities, e-mail codes kept as HMACs in Redis, hashed membership addresses, invite attribution.
- [ADR 0004](decisions/0004-profile-visibility.md): visibility rows plus one policy, relationship provider, owner preview, settings.
- [ADR 0005](decisions/0005-private-media.md): photos cleaned by the API, private S3-compatible storage, owner-only serving.
- [ADR 0006](decisions/0006-safety-and-data-lifecycle.md): blocks, reports and cases without reporter exposure, restrictions with appeal, data inventory driving export and deletion, retention sweep.
- [ADR 0007](decisions/0007-staff-administration.md): separate staff population on GoTrue, mandatory TOTP, approved role matrix, server-side admin tokens, audited actions.

## Proposals pending legal review (configurable)

- Deletion grace 14 days; export links 24 h; safety records pseudonymised and kept 12 months after closure; audit events 12 months.
- Draft legal texts (`draft-2026-12`) are placeholders, not legal documents.
- Session inactivity timeout of 30 days (`GOTRUE_SESSIONS_INACTIVITY_TIMEOUT=720h`).

## Limitations and blockers

- Emulator reliability: the Windows ADB server hung once and the emulator degraded after hours of uptime (system_server/interrupt load, "package is frozen" on clear-data). Recovered by restarting adb, dropping WSL caches (user) and a plain emulator reboot (user-approved). Not an app defect.
- Google OAuth runs in Testing mode in Google Cloud: only listed test users can sign in until the consent screen is published (production decision).
- E-mail links use the `heloyu://` scheme; e-mail apps may not open custom schemes, so the app uses code entry. HTTPS App Links need a production domain.
- Auth rate limits are per process window (Redis fixed window), not adaptive.
- Arabic varieties start on the waiting list: a proposal operations can change, not a product rule.

## Dev-data fingerprints

- Baseline after migration 0001 and the GoTrue database: `~/heloyu-review/dev-fingerprint-3.2-baseline.txt`.
- Around `make check`: before/after identical except dev Redis db2 (Celery results, written by the dev worker itself) 11 → 12 keys; tests use a separate Redis.
- Around the Maestro runs: `dev-fingerprint-3.2-before-e2e.txt` and `-after-e2e.txt` identical.
- 3.5: around every `make check` and gate run, dev app data unchanged (Redis db2 excluded: Celery results). Migration `0004` applied to dev (additive).
- 3.4: around `make check` and each Maestro run, dev app data unchanged; Redis db2 moves on its own; dev Redis db0 1 → 0 during the first Maestro run, most likely the same revoked-session entry expiring by TTL (gone before it could be inspected). The dev API image was rebuilt and migration `0003` applied (additive).
- 3.3: around `make check` and `make test-changed`, dev app data (Postgres, Redis db0) unchanged; Redis db2 (Celery results) moves on its own. One earlier difference (dev Redis db0 3 → 1) was a revoked-session entry from the manual Google check expiring by its TTL. Migration `0002` then added the catalogue tables to the dev database (`dev-fingerprint-3.3-after-dev-migrate.txt`).
