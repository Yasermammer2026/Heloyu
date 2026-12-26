# Build and test Heloyu Phase 4: Matching and persistent rooms

You are the lead engineer on Heloyu, working in my local repository (WSL, usually `~/projects/heloyu`). Finish all of Phase 4, slices 4.1 to 4.7, plus a short slice 4.0 for faster tests, and test it, without waiting for me between slices. Phases 1 to 3 are done; extend them, don't rewrite them.

## 1. How to work

**Start**

1. Check `git status`. If there is uncommitted work, leave it untouched and tell me before you change anything. Otherwise fetch and create the branch `phase-4` from the latest `origin/main`.
2. Save this whole prompt as `docs/phase-4-brief.md`. Create `docs/phase-4-status.md` in the style of `docs/phase-3-status.md`, and update it after every slice. If your context is ever shortened or restarted, reread both files and continue from the first unfinished slice.
3. Read: `AGENTS.md`, `apps/mobile/AGENTS.md`, `Doc/requirements.md` v1.1 (sections 2, 3, 4, 7, 8, 9, 12.3, 15.2, 17), `docs/testing.md`, `docs/phase-3-status.md`, `docs/design/refined-v3.md`, ADRs 0002 and 0004 to 0008, and **look at** pages 4 to 7, 10 to 15, 18, 19 and 27 of `Doc/Heloyu — Design V3.pdf` as images.
4. Run `make check` and record the result and its time as the baseline.
5. Do slice 4.0 (section 6.1) first: it makes every later test run faster. Then do steps 1 and 2 of section 5.7, so every screen starts from a good base.

**Order of authority:** `AGENTS.md`, then `Doc/requirements.md`, then Design V3 for looks, then this prompt. The findings in section 2 were checked against commit `5e27035`; confirm each in the code before acting on it. If the code shows this prompt is wrong, follow the code and record why.

**For each slice:** write acceptance criteria in the status file; write tests with the code; build backend, then API contract and typed client, then mobile, then admin; run only the affected tests while working (section 6.1); finish with one `make check` plus the affected Maestro and Playwright suites; do the visual review in section 5.7; update docs; make one or more focused commits. Don't start the next slice while a relevant test fails.

**Decide for yourself** whenever a choice can be undone. Use the defaults in section 3, keep them in settings, and list them as "proposed" in the final report. Stop and ask me only for:

- a secret or paid account you need (continue everything else with the fake provider meanwhile);
- anything that deletes development data, touches production, spends money, or sends something to real people;
- a requirement that contradicts another so badly that no safe default exists.

**Git:** push only to `phase-4`. After slice 4.1, open a draft pull request to `main` so CI runs, and keep CI green. Never merge, force-push, or push to `main`. Never run `eas build`, `eas update` or `eas submit`.

**Commit author:** I, Yasser, am the only author of every commit. Use the git name and e-mail already configured in this repository, and don't change them. Never add a `Co-Authored-By` line, a "Generated with" line, or any other mention of an AI tool or session to a commit message, even if your default settings add one. Before each push, check the new commits with `git log origin/main..HEAD --format='%an <%ae>%n%B'`. My existing commits use the name `Yaser`, so that spelling is correct. If git is set to anyone else, stop and ask me.

**Honesty:** report a test as passed only if you ran it. If the emulator can't run, finish everything else and list exactly which flows were not run. Don't weaken tests, coverage or timeouts to pass.

## 2. Problems I want you to fix or avoid

These are real gaps between today's code and Phase 4.

1. **Comfort matching would silently hide women.** `rhythm-screen.tsx` asks for gender only when "Comfortable with" is Women or Men, and saves `null` otherwise. So a woman who chose "Anyone" never appears to someone who chose "Women". Offer the optional gender question to everyone, explain why in one line ("Only used so people can choose who they feel comfortable with. Never shown."), and stop clearing it when comfort is "Anyone". Someone who doesn't answer is never matched with a person who chose Women or Men, and the app says so. Never guess gender.
2. **People were never asked whether matches may see their photo.** `photo` is not in `visibility.FIELDS`, and the permission text says it stays private until shared. Add a photo visibility tier. Existing photos stay Hidden until the owner chooses; new uploads ask. Serve another person's photo only through an authorised introduction or room route, with `no-store`.
3. **Visibility isn't connected to relationships.** `NoRelationshipsYet.blocked()` always returns `False`, and `is_blocked` has no callers. Replace it with a real provider that uses introductions, partnerships, circles, Close grants and `is_blocked`.
4. **Blocking changes nothing else.** `safety.block()` only inserts a row. In the same transaction it must cancel open introductions between the two people, end their partnership, and remove access. Unblocking never restores anything. Restricting an account, requesting deletion, pausing and losing Campus membership need equally clear effects.
5. **Dialects break exact matching.** Someone who speaks Egyptian (`arz`) can help someone learning Arabic (`ar`), but the codes differ. Use the catalogue's `parent_id`: a learner of the parent language may meet a speaker of one of its dialects, ranked below an exact match and stated openly. A learner of a specific dialect is never silently given another one.
6. **The test stack has no worker.** `compose.test.yaml` runs only the API, so matching and enrichment would never happen in end-to-end tests. Add test worker and beat services behind a Compose profile used only for end-to-end runs. Integration tests start their own in-process worker on the same broker, so the two must never run together.
7. **Async clients in Celery.** Each task uses `asyncio.run`, so the cached Redis client and database engine belong to a dead event loop on the second task. Follow `modules/privacy/tasks.py`: create and close fresh clients per task. Register new task modules in `celery_app.py`.
8. **Lost jobs.** Never enqueue before commit. Save durable "pending" state in PostgreSQL, enqueue after commit, and let a beat sweep pick up anything missed.
9. **Editing after onboarding.** `(app)/_layout.tsx` redirects active accounts away from `/onboarding`. Give the new questions their own route under settings. Don't move existing accounts back to `onboarding` status: compute "ready for matching" separately, so nobody loses access.
10. **A room with no messages is a dead end.** Full chat is Phase 5. In Phase 4, each person gives one short hello (section 5), and the room shows it with the opening question and says honestly that messages come next. Put matching behind a server setting, on in development and test and **off in production** until Phase 5 is ready.
11. **Nobody would notice an introduction.** Push is Phase 5, but offers expire. Send a content-free e-mail through the existing adapter ("Someone would like to say hello"), with no name, photo, language or university. Respect `notify_new_introductions` and quiet hours, never send twice, and don't send if the offer has ended.
12. **V3 shows things that don't exist yet.** Don't ship "Talk now", "Read", "3 free now", tonight's gathering, unread badges, voice notes, translation, calls, or invented waiting times.
13. **OTA updates can break the preview app.** `runtimeVersion` follows the app version. Avoid new native modules in Phase 4. If one is truly needed, bump the version in `app.json`, rebuild the development client, and tell me.
14. **Easy to forget:** every new table goes in the privacy inventory (`OWNED` / `ABOUT_THEM`); every route needs a policy (`test_route_policies.py`); new modules join `critical_coverage.py`; `is_fictional` accounts are never matched, except the local test people in section 4.8; new environment variables must be added to `compose.yaml` explicitly, plus `.env.example` and `docs/environment.md`.
15. **Stale docs.** The README still says Phase 2 and `docs/architecture.md` says no schema exists. Correct both.

If you find other problems, fix the ones that affect Phase 4 with a regression test, and list the rest in the final report. Tell me when you see a better approach than this prompt.

## 3. Tools and default decisions

| Topic           | Use                                                                                                                                                                                                                    |
| --------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Matching        | Plain, deterministic Python. No embeddings, vector database, machine learning or new matching library                                                                                                                  |
| Source of truth | PostgreSQL transactions, constraints and row locks. Redis only for the ranking cache and rate limits                                                                                                                   |
| Background work | The existing Celery worker and beat                                                                                                                                                                                    |
| AI              | Official `openai` Python SDK, Responses API, strict Structured Outputs with Pydantic, behind a typed interface with a fake for tests                                                                                   |
| AI model        | `OPENAI_PROFILE_MODEL`, starting candidate `gpt-6-luna` with the lowest reasoning effort that passes the evaluation. Check OpenAI's official model page first: models change, and `gpt-5.4-nano` is already deprecated |
| Mobile          | What is installed: Expo Router, TanStack Query, React Hook Form + Zod, `@/ui`, design tokens, `react-native-svg`                                                                                                       |
| Live updates    | Refetch on focus and a modest poll while a waiting or introduction screen is open. WebSockets are Phase 5                                                                                                              |
| Motion          | React Native `Animated` with the native driver (ADR 0008; Reanimated doesn't load in this Jest setup)                                                                                                                  |
| Tests           | pytest, Jest + RNTL, Playwright, Maestro, all through the existing `make` targets                                                                                                                                      |

Default product rules, all configurable and marked "proposed" under DEC-01 and DEC-03:

- An introduction lasts 48 hours. V3 shows about a day, but without push that is too short.
- Use the configured active partner limit and the configured circle limit (default two) per person. Allow one open introduction per format, on request only.
- After "Not now" or expiry the pair isn't suggested again for 90 days. After a block or an ended partnership, never automatically.
- Someone who lets two introductions in a row expire is paused gently, told why, and resumes with one tap.
- A circle starts when 3 people accept, and fills to 5.
- AI profile help is **opt-in and off by default**, with its own consent, separate from Spark. The structured-answers path is equally complete.

Write ADRs for: the matching engine and concurrency, AI enrichment and privacy, circles and rooms, and navigation.

## 4. The slices

Slice 4.0, faster tests, is in section 6.1. Section 4.8, local test people, is part of slices 4.4 to 4.6 and must be done before the 4.7 release gate.

### 4.1 Questions about you (ACC-13, ACC-14)

- Add the required profile: self-description and communication style, topics you enjoy, what you'd like in a partner, learning motivation, and practice frequency. Reuse existing answers for languages, interests, modes and "Why this language?"; don't ask twice.
- The Why question requires one to three reasons and up to 140 characters of nonempty text. Other questions accept "Not sure yet" in one tap. Never force sensitive disclosure.
- Save drafts on the server per answer, with a revision number, so leaving the app loses nothing and two devices can't silently overwrite each other.
- New accounts answer in onboarding. Existing accounts are asked before their first matching request and keep everything else.
- Answers are private except the written Why line shared at the owner’s chosen visibility. Never log answers.
- Add "How we match you" in settings: see, edit, correct or remove everything used.
- Handle old clients safely: an added onboarding step must not crash the installed preview app.

### 4.2 Optional AI profile (MAT-12, MAT-13, AI-S02 to S10)

- Send only the allowlisted answers and language context. No name, ID, e-mail, university, gender, country, photo or messages. Warn people not to include contact details, and strip obvious e-mails, phone numbers and links before sending.
- Output only values from fixed, versioned lists (topics, communication preferences, motivations, partner preferences) with an "unknown" state. Reject anything else. No free text from the model reaches another person. Never infer health, religion, politics, ethnicity, sexuality, gender or attractiveness.
- Treat answers as untrusted data: no tools, strict schema, small token limits, timeout, bounded retries, per-person and daily spending caps, and a kill switch.
- Set `store=false`. This doesn't remove OpenAI's abuse-monitoring logs (up to 30 days by default), so the consent text must not promise "nothing is kept". List provider terms, data region and legal review as open before production.
- One job per input hash. Discard stale results if answers changed, consent was withdrawn, or the account was deleted. A removed attribute stays removed after re-enrichment.
- Withdrawing consent cancels pending work, deletes derived features, and returns to structured answers.
- CI and automated tests use the fake only. If `OPENAI_API_KEY` exists in my `.env`, run a small, capped, separate evaluation with synthetic EN/AR answers (including dialect, mixed language and prompt injection) and report quality, tokens and cost. If it doesn't, mark it "not run". Never print the key or ask me to paste it in chat.

### 4.3 Matching engine (MAT-04 to 06, 13, 14)

Write it as pure functions, separate from the database.

- **Hard filters first, checked in both directions:** active and ready accounts, not fictional, not paused, no block, not excluded, language pair open, shared mode, the same format wanted, both people's comfort choice, both people's scope, and free capacity. Never relax one silently.
- **Then rank** with the MAT-06 baseline: language 30, level 20, interests 20, availability 5, commitment 10, communication 15. Count goals with interests, and style and partner wishes with communication, so the approved weights stay unchanged. Version the rules.
- Convert availability with real time zones and daylight saving. Missing or "not sure" answers score neutral: never a penalty, never a bonus.
- Results are reproducible. Break ties by waiting time, then a stable ID. Waiting time slowly raises priority but never bypasses a filter.
- Explain with shared facts both people may see ("You both like philosophy"). Never show a score, a private answer or an AI-derived label.
- Cache only IDs and scores per person in Redis, with a short TTL and keys that include the rule and input versions. Recheck every hard filter in PostgreSQL before offering, accepting and opening a room. With Redis down, compute directly.
- Build a synthetic population simulator (seeded, several sizes, uneven EN/AR supply, women-only comfort, night-shift availability). Report match rate, waiting time and fairness, compare at least one alternative weighting, and don't call any weights final.

### 4.4 Partner introductions (MAT-01, 02, 07 to 10)

- Follow the states in requirements section 3.2, enforced by one state machine. Use one introduction model with participants for both partners and circles.
- Both must accept independently. The first yes is never revealed as pressure, and a decline never says who or why.
- Use database constraints and row locks taken in a fixed order. Accept, decline, cancel and request are idempotent.
- Expiry is decided by server time when read or acted on, not only by the sweep.
- Support cancel, pause, resume, change preferences, end a partnership and ask for someone new.
- When nobody fits, say so truthfully and offer choices the person can make: a wider scope, another format, or the language waiting list. They choose; the system never does.
- Rate-limit matching actions.

### 4.5 Circles (MAT-03, 15; CIR-02, 04, 05)

- Everyone shares the same target language and compatible levels, and **every pair** passes blocks, comfort and scope. Prefer including a strong speaker, but don't require one.
- Show "2 of 3 said yes" without names until the circle opens. Then invite people one seat at a time up to 5, checking each new person against every member. Joining explains that the circle may grow.
- Test that two people accepting the last seat gives exactly one place.
- If two members block each other, the person who blocks is told first that they will leave this circle and get priority for another; the others see only that someone left. Report without blocking stays available. Mark this rule "proposed".
- Quiet members keep their seat. No automatic removal in Phase 4. If a circle drops below 3, it stays open and refills with consent.
- No private contact between circle members without a separate mutual introduction.

### 4.6 Rooms (CIR-01 to 05, ACC-10, SAF-02)

- Create the room and memberships in the same transaction as the final yes. Rooms and history survive sign-out and restart.
- Each room shows people as permitted, their hellos, the opening question, language and level, the real member count, and local time only if both allow it.
- Safety actions in every room: Mute, Leave, Report, Block (V3 p. 19). Mute is private. Leave ends access at once. Reports can point to the room or hello as evidence.
- A person can grant or remove **Close** for one individual, and the visibility policy honours it.
- Someone outside the room gets 404 for everything in it, including photos. Test former, blocked, restricted and deleted members.
- Curated EN/AR opening questions live in `content/`; no AI needed. Design the tables so Phase 5 can add messages without rewriting them, but don't build messaging.

### 4.7 Quality and release gate

See section 6.

**Admin, alongside the slices:** match queue totals, waiting times, circle capacity, AI usage, cost and errors, plus audited switches to pause matching or AI. Aggregates only, with small groups hidden. Staff never see answers, hellos, derived features or rankings except the evidence attached to a report. Extend the role matrix and its tests.

### 4.8 Test people, so I can try it alone (local only)

Build the partner part with slice 4.4, and extend it for circles in 4.5 and rooms in 4.6.

- `make test-people EMAIL=<my local account>` adds about 12 varied fictional people (EN/AR, different levels, interests, times and comfort choices) to my **development** app. Running it again adds no duplicates.
- They go through the real matching rules, never a shortcut. Within a few seconds most say hello, one says "Not now" and one never answers, so I can see each result. Enough of them fit to open a circle and a room.
- They can be matched only with the account named in the command, and never with anyone else who uses the development server, such as someone with the preview app.
- The app shows a clear "Test" label on them everywhere, in English and Arabic. They have no sign-in, no real e-mail address and no photo of a real person, and they don't count in admin totals.
- They don't write messages. Automatic replies belong to Phase 5.
- `make test-people-remove` first shows what it will remove, then removes only these people and the introductions, circle seats and rooms that exist because of them. My account and answers stay unchanged, and a circle or room that includes another real account is never deleted.
- Both commands refuse to run unless the environment is `development` and the database is the local development one. Matching checks the environment again, so test people can never be matched in production even if their rows exist there.
- Test all of this on the test stack: running twice, removal with a real account beside them, a second real account that must never meet them, and refusal for production and for a non-local database. Don't run either command on my development data yourself; tell me how in the report.

## 5. UI and UX: modern, calm, elegant

This is as important as the matching engine. A screen that works but looks like a stack of boxes is not finished. The feeling to reach: **a warm introduction by a friend, in a beautifully made space.** Not a dating app, a quiz or a feed.

Design V3 stays the base. Reuse `@/ui` and the tokens, and never hard-code colours, sizes or text. You may improve on V3 where 5.1 says so; record it in the navigation and design ADR.

### 5.1 Where today's look falls short, and what to do

1. **The app lost V3's heading font.** V3's big headings match Bricolage Grotesque ExtraBold, but the app uses Figtree for everything, so it looks plainer than the design. Add `@expo-google-fonts/bricolage-grotesque` (open licence, no native module) and use it at 800 for Latin `display`, `title` and `headline`. Keep Figtree for all other Latin text and IBM Plex Sans Arabic for Arabic. Check line heights, clipping and every existing screen.
2. **V3 p. 10 is too busy:** steps, rings, three scopes, two bars, a banner and three buttons. Keep one hero, one status line and one action.
3. **Too many strong colours at once.** Allow one solid colour area per screen; everything else sits on paper, white or a quiet tint.
4. **V3 relies on illustrated portraits we don't have.** Design first for people with no photo: a large bubble in the person's colour with an elegant initial. It must look intended, not missing. Never use stock or generated faces.
5. **Dashed boxes look unfinished.** For something still coming, use a soft tint with gently breathing seats or rings.
6. **Tall screens end half empty.** Compose the whole height: hero in the upper part, main action within thumb reach.
7. **Light theme only.** V3 and the app have no dark design. Don't add one now, but use only semantic colour tokens so it can come later.

### 5.2 The rules of the look

- **One idea per screen:** one clear sentence, one hero, one main action. If something can be removed, remove it.
- **Type does the work:** a strong size difference between heading and text, short lines, at most three text styles in one group, and nothing under 14 dp except overlines.
- **Space:** 24 dp screen edges, 32 to 48 dp between sections, 8 to 16 dp inside groups. Prefer space to divider lines, and never put a card inside a card.
- **Shape:** the speech bubble with one tight corner is our signature. Use it for people, hellos and main buttons, not for everything.
- **Depth:** flat, with the soft `card` shadow only on the hero card and `overlay` on floating layers. No glass, neon, gradients or decoration without meaning.
- **Colour has meaning:** tangerine is me, teal is my partner, sun is a highlight, lilac is AI only. So a circle uses its members' colours, never lilac.
- **Icons:** the existing rounded line icons, one weight, with text wherever the meaning isn't obvious.
- **Words:** short, warm and exact. No exclamation marks, no jargon such as "queue", "match score" or "enrichment".

### 5.3 The screens

**Navigation bar.** A floating ink bar: People, raised tangerine Talk bubble, Explore. The current place has a brighter icon, a label and a small marker, not colour alone. It sits above the system gesture area and never covers the last item. Your avatar at the top opens your profile. A badge only for a real count. Hidden in questions, introductions and rooms. This replaces "no tab bar" in ADR 0008.
_Motion:_ the marker slides, and the pressed icon settles with the small spring.

**1. Questions about you** (`4.1`). One question at a time as a conversation, like V3 p. 5. The question is the large heading; the previous answer moves up and becomes quieter. Below it: a comfortable answer field, three example answers to tap and edit, and "Not sure yet" as a calm equal choice. Thin progress line at the top, "Next" above the keyboard. Aim for under three minutes in total and count the taps.
_Motion:_ the answer becomes a tangerine bubble and rises; the next question fades in.
_States:_ "Saved" appears quietly; offline keeps the text and says "Kept on this phone"; an error keeps every word; coming back opens the same question with "Welcome back".

**2. AI choice** (`4.2`). A single lilac page: "Want help describing yourself?", then three short lines: what is sent, what is never sent, who reads it. Two buttons of equal size: "Yes, help me" and "No, use my answers". No pre-chosen option, no pressure.
_States:_ working ("We'll have it ready soon, you can carry on"), ready for review, unavailable ("Your own answers work just as well").

**3. How we match you** (`4.1`, `4.2`). A readable summary, not a settings table: "You enjoy…", "You like to talk…", "You'd like someone who…". Tap a line to edit it. AI suggestions carry a small lilac mark and can be removed, with undo. A clear line at the top: "Only you see this."

**4. Your hello** (`4.4`). The live preview is the hero: your bubble exactly as someone else will see it, updating as you type. A gentle counter only near the limit of 140. Label: "People we introduce you to will see this." It is optional. Block links and contact details with a kind explanation.

**5. Finding your people** (V3 p. 10). Your avatar in the centre of large, soft tangerine rings filling the upper half. One sentence under it: "Finding your people". One status line that is always true, then one quiet button, "Tune", which opens scope and preferences in a sheet. No fake dots that look like people, and no invented time.
_Motion:_ rings breathe slowly, about four seconds. With reduced motion they stay still.
_States:_ looking ("You can close the app. We'll e-mail you"); nobody fits yet, with one or two choices the person can make; paused, with rings at rest and "Resume"; offline.

**6. Introduction** (V3 p. 11). The most beautiful moment in the app. A deep teal area with a curved lower edge holds two large bubbles of equal size, slightly overlapping. Then the heading "Lina, meet Omar.", one line of permitted facts, up to three things you share, and their hello as a large bubble. At the bottom: "Not now" and "Say hello", same height and equally easy to read, with the time left in words underneath. Report and block sit behind one small shield icon.
_Motion:_ the two bubbles come in from each side and settle, then the heading and hello follow, all within 700 ms and only once. After yes, your bubble gives a small nod and the screen changes to "We'll let you know."
_States:_ no photos; one photo; long names; no shared interests (say what language you can help each other with); waiting for their answer, with "Take it back"; expired ("This one has passed. We'll keep looking"); no longer available, without a reason.

**7. It's a yes.** When both accept, a short full-screen moment: the two bubbles come together, "You both said hello", and one button, "Open your room". No confetti or sound.

**8. People, the home screen** (V3 pp. 12, 13). "Hi Lina" and your avatar. The most important thing now is one large hero card: a waiting introduction, else your partner, else your circle, else "Meet someone". Everything else is smaller and quieter below it. Replace "Introductions open soon".
_States:_ brand new; waiting; one partner; partner and circle; paused; loading with skeletons in the same shape; error without losing what was shown.

**9. Your circle.** Five seats in a loose ring, the empty ones softly tinted. Before it opens: "2 of 3 said yes", without names. When it opens, people appear one by one with their own colours. Joining explains in one sentence that the circle can grow to five.
_States:_ invited, waiting for others, opened, a free seat, someone left ("Someone left the circle"), full.

**10. Room** (V3 pp. 14, 16). Partner rooms have a teal header; circle rooms use a quiet paper header with the members' colours. The hellos sit as real speech bubbles, then the opening question on a sun card. At the bottom, one calm line: "Messages come next. Your room will be here." No disabled text box that looks broken. The shield opens "Your call" (p. 19): Mute, Leave, Report, Block as four large tiles, each explaining its effect before it happens.
_States:_ new, muted, someone left, ended, no access.

**11. Talk and Explore.** Talk lists real rooms as large, easy rows with people's bubbles; when empty, V3's "Quiet, for now." with "Meet someone". Explore is one finished-looking page with an original illustration in the existing code-drawn style and a short "Stories, words and reading are on their way." No fake cards.

**Admin.** Keep the current style: grouped numbers, clear labels, one chart only where a trend matters, and the same loading, empty and error care.

### 5.4 Motion

- Use the existing motion tokens: 120 ms for a press, 200 ms for a change, 320 ms for an entrance, 70 ms between items. The introduction may take 700 ms in total.
- Animate only position, scale and opacity, on the native driver. Motion explains what changed and never delays a tap.
- One moving thing at a time while waiting. Everything holds still with reduced motion.
- No haptics now: they need a new native module.

### 5.5 Arabic is designed, not translated

- Review every Arabic screen as its own design. Arabic headings may need different line breaks, size or spacing to feel as strong as the English ones.
- Mirror layout, bubble corners, arrows, progress and the direction of entrances. Don't mirror clocks, checks, digits or logos.
- Write natural Arabic that suits any gender. "Lina, meet Omar" needs care: "هذا / هذه" assumes a gender, so use wording such as "لينا وعمر، حان وقت التعارف". Handle all plural forms.
- Isolate names and hellos in mixed scripts. Follow the app's existing digit policy.
- List all new Arabic text in one table for my review.

### 5.6 Accessibility

48 dp targets, real labels, announced state changes, logical focus order, tested contrast, 200% text without clipping, and meaning never by colour alone.

### 5.7 How to reach the quality: design, look, improve

1. **Before slice 4.1,** fix the heading font, then add any missing shared components (navigation bar, person hero, pair, seats, waiting rings, hello bubble, choice pair) to `@/ui` and the development showcase.
2. Add a development-only gallery of every new screen in **every state**, using fictional data, so each can be opened directly without playing the whole flow.
3. For the Introduction and Finding screens, make two different compositions in the gallery, compare them, keep the better one and delete the other.
4. For each screen, take emulator screenshots in English and Arabic, at normal size and on a small screen (360 × 640 dp), plus 130% text and a very long name. **Open and look at each image.** Compare it with the matching V3 page.
5. Score each screen from 1 to 5 on this list:
   - Is it clear in three seconds what this is and what to do?
   - Is there one obvious hero and one main action?
   - Are spacing, alignment and edges exact?
   - Does the type have strong, elegant contrast?
   - Is colour calm and meaningful?
   - Does it feel warm and human, not like a form or a dating app?
   - Is the Arabic as good as the English?
   - Are waiting, empty and error states as well made as the main one?
   - Is anything there that could be removed?
6. Fix and repeat until every line is at least 4. Name the weakest thing in each round; if you find nothing to improve in the first round, look again. After four rounds, keep the best version and tell me what still bothers you.
7. Record two or three short screen videos (introduction, waiting, circle opening) and check that motion is smooth and not distracting.
8. A slice with screens isn't done until this review is done. Save before and after images and the scores in `~/heloyu-review/phase-4/index.html`, outside the repository, as in Phase 3.

If you can't view images, say so clearly, don't invent scores, and leave the gallery and screenshots for me to judge.

### 5.8 Small related fixes

Make quiet hours editable with a simple hour list in a sheet (the API already supports it), and stop dialect names being cut off ("Egyptian Ara…").

## 6. Testing

### 6.1 Slice 4.0: quicker tests that catch the same problems

Run fewer tests while working and speed up the slow ones, but never test less before finishing. Keep this slice small, and commit it separately.

**Where the time goes today:** Phase 3's release gate took 55 minutes: about 50 for the 10 Maestro flows and about 5 for everything else. So the emulator matters most.

**Fix the incremental selection (`scripts/affected.mts`):**

- `MAESTRO_FLOWS` lists only 3 of the 10 normal flows, and a change under `apps/mobile/src/features/` names no flow at all. Read the flow list from `.maestro/` (without the `screenshots` ones), and map each feature, route and subflow to the flows that use it. A test must fail if a flow or feature folder has no mapping.
- Any backend source change runs every integration test. Select by module, including the modules that import it. Changes to `core/`, `infrastructure/`, models, migrations, `conftest.py` or shared test support still run them all. You may use `pytest-testmon` in tier 1 only, if you first show it works here with the async tests.
- A shared package change runs the whole mobile suite. Use Jest's `--findRelatedTests` on the changed package files if you confirm it follows the workspace imports; otherwise keep the full suite.
- Anything it can't classify still falls back to `make check`.

**Make the slow suites faster:**

- **Maestro:** `profile`, `safety`, `campus` and `journey` each repeat sign-up and onboarding through the screens. Keep the real screens in `auth-email`, `auth-arabic`, `onboarding`, `campus` (its invite starts before sign-up) and `journey`. For `profile`, `safety` and the new Phase 4 flows that don't test sign-up, create a ready account through the test API and only sign in. Keep every assertion. Keep flows one at a time on one emulator, because this PC is short of memory.
- **Backend:** try `pytest-xdist`, giving each worker its own `*_test` database and Redis databases, with the existing safety guards extended and tested. Tests that share the broker, change migrations or measure time run alone. Keep it only if it is faster and three full runs in a row pass.
- **Test stack:** while working, start it once with `make test-env-up`, reuse it, and stop it with `make test-env-down` at the end of the slice. Reset it with `make test-db-reset`.

**When to run what:**

| When                         | Run                                                                                                 |
| ---------------------------- | --------------------------------------------------------------------------------------------------- |
| After an edit                | `make test-changed`                                                                                 |
| A test fails                 | Only that test until it passes, then `make test-changed`                                            |
| After commits inside a slice | `BASE=<commit where the slice started> make test-changed`                                           |
| End of a slice               | One `make check`, plus the affected Maestro and Playwright suites                                   |
| End of Phase 4               | One `make release-gate` on the final tree. It includes everything in `make gate`, so don't run both |

If nothing changed since a run passed, don't repeat it; the existing `REUSED` result is enough. Emulator and browser suites are never reused.

**Prove nothing was lost:**

- Record times before and after, the number of tests in each suite, and coverage. No test or assertion disappears without a named replacement, and coverage doesn't drop.
- Temporarily break one thing in the backend, a shared package, a mobile feature and a permission check. The incremental run must fail each time. Then restore the code.
- Follow `AGENTS.md` rule 13: no new result reuse in gates. Never skip, delete or loosen a test, or raise a timeout, to save time.
- If an idea isn't clearly faster or makes tests unreliable, undo it and say so. Update `docs/testing.md`.

### 6.2 What to prove

Follow `docs/testing.md`. New matching, rooms, enrichment and consent code needs at least 90% line and branch coverage and a test for every denial path. Besides the normal cases, prove these:

- **Races, on real PostgreSQL with separate connections:** both accept together; accept against expiry, cancel, block, pause, restriction and deletion; two workers offering the same person; two people taking the last circle seat; the same request sent twice.
- **Zero AI calls** during matching, refresh, retry and circle formation: the test fails if the provider is touched.
- **No private data leaks:** seed unique marker text in private answers, then search API responses, logs, Redis, e-mails, admin and other people's exports for it.
- **Failure:** OpenAI slow, down, refusing or returning nonsense; Redis down; worker restarted mid-job; job delivered twice. Matching still works or resumes, and nothing is lost or duplicated.
- **Time:** daylight-saving changes and expiry, using an injected clock, never sleeps.
- **Privacy lifecycle:** export and deletion cover every new table, and a remaining partner sees a safe state when the other person deletes.
- **Migrations:** upgrade from a Phase 3 database with existing accounts, down and up again, without data loss.
- **Speed:** measure the matching pass and main endpoints with a synthetic pool, check the query plans, and report p50/p95 with the setup. Don't invent a target as if it were approved.

**Maestro with one emulator:** drive the second person through the test API from a script, like the existing Mailpit helper, limited to the local test stack. Add flows for: the new questions with a resumed draft; an existing account completing them; partner introduction to open room; "Not now"; a circle reaching three; room safety with block; and the Arabic journey. Use unique accounts and no fixed sleeps.

**Before you call Phase 4 finished:**

1. Review your whole diff twice as a critic: once for security, privacy and races, once for UX and Arabic. Fix what you find.
2. Run every new flow by hand on the emulator in English and Arabic.
3. When everything else is green, run `make release-gate` on the final tree. If it fails, fix the cause, rerun only the failed tests until they pass, then run the release gate again, because the tree changed. If the PC lacks memory, tell me what to close rather than overriding the check.
4. Confirm CI is green, `make up`, `make admin` and `make mobile` work, and development data is unchanged except for additive migrations.
5. Update requirements notes, traceability, architecture, README, environment and testing docs. Tick a requirement only when all of it is met.

## 7. Final report

Write `docs/phase-4-report.md` and mark the pull request ready for review. Then give me a short summary in simple words:

- what works now, and how I can try it alone in five minutes with `make test-people`;
- test results with real numbers, anything not run, and test times before and after slice 4.0;
- what you changed from this prompt, and why;
- the screen gallery, the final scores, and the two screens you think are weakest;
- decisions I need to approve: weights, time limits, circle rules, AI consent text and Arabic copy;
- what must happen before real users: Phase 5 messaging, legal review, OpenAI terms;
- your three best suggestions for Phase 5.

Start now with section 1, and keep going until section 7 is done or you reach one of the stop conditions.

Question preparation follows talk style and Why. Notice introductions-3 covers both. Unfinished starters can be saved as drafts only.

Active partners and an open partner introduction use PARTNER_LIMIT places. Breaks are unlimited and end only after bilateral readiness and a locked check for both places.
