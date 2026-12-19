# Heloyu — Product & Software Requirements Specification

**Version:** 1.0 (consolidated working specification)  
**Date:** 18 December 2026  
**Product:** Heloyu · iOS and Android  
**Application ID:** `com.heloyu.app`  
**Status:** Product requirements baseline for review; not a claim that features are implemented.

## 0. How to use this document

This is the master product and engineering requirements checklist for Heloyu. It consolidates the earlier language-exchange specification, the final Heloyu Design V3, the AI product discussion and the Phase 2 engineering plan. Design V3 is the authoritative visual and interaction reference; this document specifies behaviours, constraints and acceptance criteria. If older documents conflict with V3, V3 takes precedence. Decisions made in later approved ADRs or product revisions should be reflected here.

- **Core**: required for a safe, useful initial release (MVP).
- **Expansion**: intended product scope, delivered after the core is validated.
- **Proposed**: details or targets that need product approval, research, testing or legal review before being treated as binding implementation decisions.
- `[ ]` means a requirement has not been verified against a running implementation. Mark it complete only after implementation, tests and acceptance evidence. The foundation is reported as runnable, but this file does not independently verify the repository.
- Requirements have stable IDs so issues, tests, designs and releases can reference them. Phase numbers beyond 2.1 below are suggested sequencing, not evidence of an approved schedule.

**Status as of 18 December 2026 (end of Phase 2.1):** 4 requirements complete (ARC-09, ARC-11, TST-01, TST-07) and 13 partially met (marked _Partial_ with what remains). Evidence: `make check`, `make test`, `make test-e2e` and [docs/testing.md](../docs/testing.md). No product features are implemented yet.

## 1. Product vision and principles

Heloyu is an AI-native platform for meaningful human connections through language. It connects people who want to learn from each other, not people looking for followers, popularity or an endless supply of strangers. Its core experience is an ongoing relationship with a language partner or a small circle, supported by useful conversations, shared experiences and gentle learning assistance.

**AI should facilitate human connection, not replace it.**

**Less interface. More connection.** Design V3 expresses this as *Show more. Say less.*

- [ ] **VIS-01 (Core)** — Automatically introduce compatible learners instead of requiring a public profile directory, swipe-based discovery, following, cold DMs or manual browsing of people.
- [ ] **VIS-02 (Core)** — Make reciprocal one-to-one language exchange and permanent five-person circles the foundations of the product. A relationship should persist across sessions rather than being discarded after one conversation.
- [ ] **VIS-03 (Core)** — Put meaningful conversation ahead of correctness, gamification and engagement pressure. Asynchronous text is a complete first-class experience; voice and video are choices, never prerequisites.
- [ ] **VIS-04 (Core)** — Keep people private until an appropriate introduction or joining flow; require mutual consent to connect. Users can pause, mute, leave, report or block without punishment.
- [ ] **VIS-05 (Core)** — Treat Heloyu as a language learning and cultural exchange community, not a dating app, social feed, public popularity network or AI companion service.
- [ ] **VIS-06 (Core)** — Use AI both behind the scenes and as optional user-facing assistance. Never impersonate users, auto-send messages or use AI to replace their partners.
- [ ] **VIS-07 (Core)** — Keep essential matching, communication and safety accessible without a paid subscription.
- [ ] **VIS-08 (Expansion)** — Allow people to read, play, tell stories, discuss ideas and learn together in the same ecosystem, including learners from university campuses and the wider world.

### 1.1 Target users and outcomes

- Adults seeking serious but comfortable language practice, including beginners, intermediate and advanced learners.
- People with limited availability or a preference for text-based, asynchronous communication.
- University students seeking verified campus or cross-campus language exchange, without making university affiliation necessary.
- People seeking cultural understanding, deep conversation and mutual learning rather than competitive lessons or follower counts.
- Desired outcome: a learner finds compatible people, starts a meaningful exchange, returns to those same people, and notices progress without feeling pressured.

## 2. Accounts, onboarding and profiles

- [ ] **ACC-01 (Core)** — Registration and sign-in via email, Google and Apple, using secure account linking where identities overlap; sign-out, verification, session management and account recovery. Include an existing-account entry point. _Partial (Phase 3.2, 2026-12-19): done — email registration with a 6-digit device-bound code, sign-in, sign-out (here/everywhere), refresh rotation, password recovery and the "I have an account" entry, through self-hosted GoTrue behind the API (ADR 0001); OAuth PKCE and verified-email linking tested against a mock provider; mobile screens in EN/AR verified by Maestro on the Android emulator; remaining — real Google sign-in check (needs the user's OAuth import), Sign in with Apple (configuration only: no Apple Developer account), session management UI (3.6)._
- [ ] **ACC-02 (Core)** — Begin with 18+ eligibility, explicit age attestation and community/privacy terms before participation. Define age-assurance safeguards and review launch eligibility before public release; do not mark verification as proof of safety. _Partial (Phase 3.2, 2026-12-19): done — date of birth checked server-side (18+, not future, not implausible) before any account exists, versioned Terms and Privacy acceptance recorded, OAuth accounts gated until they confirm eligibility; remaining — the V3 p. 7 "I'm 18 or older" attestation and community rules (3.4), age-assurance safeguards and launch-eligibility review (DEC-02); legal texts are drafts pending legal review._
- [ ] **ACC-03 (Core)** — Collect the learner's target language or dialect, current proficiency (CEFR A1–C2 or an equivalent mapping, including beginner/unknown), native/fluent languages and their learning goals. Permit multiple spoken and target languages with distinct levels and goals; an active learning language controls the current experience.
- [ ] **ACC-04 (Core)** — Collect display name, broad home region, what fills their days, reasons for learning, self-description (e.g. three words), optional photo, and user-selected disclosure settings. Do not require exact home location or public identity details.
- [ ] **ACC-05 (Core)** — Offer interest selection (e.g. family, food, philosophy, books, music, sport, travel, film), preferred communication mode (text/voice/video), partner/circle or both, availability/time zone, practice frequency and optional comfort preferences for whom they talk to.
- [ ] **ACC-06 (Core)** — Offer matching scope: Campus, Country or World. Campus requires appropriate university affiliation; geographic broadening must be transparent and user-controlled. Do not reveal precise location or silently broaden restricted preferences.
- [ ] **ACC-07 (Core)** — Offer optional university verification using institutional email and one-time code, with invite attribution and a skip path. Support a university membership record distinct from identity verification; non-students can join normally.
- [ ] **ACC-08 (Expansion)** — Optional identity/liveness verification, reflecting the V3 short check experience. Process verification material securely, delete raw capture after necessary processing as promised, retain only the necessary verification result/metadata, and validate vendor behaviour. Never represent a badge as a safety guarantee. Verification implementation and age-assurance policy require review.
- [ ] **ACC-09 (Core)** — Onboarding explains private-by-default access, mutual consent, safety controls and optional Spark AI. Separate matching-data use from user-invoked/consented conversation assistance.
- [ ] **ACC-10 (Core)** — Allow edits to languages, level, interests, availability, comfort preferences, scope and profile field visibility. Visibility is granular (e.g. Matches, Close, Hidden), enforced server-side. Define "Close" before launch as an explicitly granted relationship visibility tier, not an inferred intimacy score.
- [ ] **ACC-11 (Core)** — Enable pause/resume matching without losing existing relationships, reading history, saved words or progress. A blocked or departed relationship cannot be automatically restored.
- [ ] **ACC-12 (Core)** — Settings include profile visibility, blocked people, notification preferences, quiet hours, larger text, app language, optional Spark AI, verification, university, search scope, rules/privacy, export data and account deletion.

**Acceptance:** A new adult can complete onboarding using email and no optional verification/photo; change preferences; switch Arabic/English; pause introductions while retaining existing rooms; and inspect/change every disclosed profile field. An unauthorized user cannot fetch hidden fields via APIs or realtime channels.

## 3. People — automatic introductions and matching

### 3.1 Matching lifecycle

- [ ] **MAT-01 (Core)** — Create match requests for the active target language, selected mode (partner/circle), scope and preferences. Show matching progress, partial circle availability and estimated waiting time when supported by real data; allow tuning preferences, cancelling and pausing. Provide useful activities while waiting (Talk now when available, Read alone, Explore).
- [ ] **MAT-02 (Core)** — For individual partners, prioritize complementary languages: each learner can help the other with a target language. Consider compatible level, interests, goals, availability, communication preferences and desired commitment. A reciprocal match need not imply equivalent proficiency in both languages.
- [ ] **MAT-03 (Core)** — For circles, prioritize a shared target language, compatible proficiency, common interests and practical availability. Native languages can differ; prefer native/advanced speakers when feasible, without making their presence an absolute prerequisite.
- [ ] **MAT-04 (Core)** — Filter eligibility before ranking: account status, adult policy, blocks in either direction, restrictions, user-selected communication/comfort/scope constraints, membership capacity and previously excluded candidates. A ranking model cannot override hard exclusions.
- [ ] **MAT-05 (Core)** — Initially use interpretable rules and structured profile/preferences rather than ML. Rank eligible candidates by language compatibility, level, interests, availability, commitment and communication preference. **Matching never reads chats**: no message text, transcripts, AI embeddings/summaries of chats, private vocabulary or inferred intimate traits may enter matching features, even if Spark is enabled.
- [ ] **MAT-06 (Proposed)** — Validate initial ranking weights from the earlier requirements: 30% language compatibility, 20% proficiency, 15% interests, 15% availability, 10% commitment, 10% communication preference. Treat as a tunable baseline, not a validated optimal score. Explain matches in ordinary terms without exposing precise internal scores or private data.
- [ ] **MAT-07 (Core)** — Present a limited, scoped introduction with the permitted profile preview, shared interests, available context and optional translation of a greeting. Accept (Say hello) or decline (Not now); a private room opens only after both accept. Show expiry; expiry/decline requeues eligible users fairly. No unsolicited messages.
- [ ] **MAT-08 (Core)** — Prevent duplicate assignments, double acceptance races, stale offers, mutually blocked matches and duplicate queue entries using transactional checks and idempotent operations. Revalidate eligibility at acceptance and room creation.
- [ ] **MAT-09 (Core)** — When there are too few compatible people, show a truthful waiting state, allow the user to request a broader permitted scope or another eligible format, and keep constraints until explicitly changed. Support language-specific waitlists and notifications when sufficient supply returns.
- [ ] **MAT-10 (Core)** — Allow a user to end an active partnership and request a replacement; retain only permitted personal learning records. Set concurrent relationship limits based on pilot data (no unlimited introductions by default).
- [ ] **MAT-11 (Expansion)** — Improve ranking and scheduling with opt-in structured preferences, aggregate quality outcomes and experimentation. Monitor match fairness and cold-start performance; keep a deterministic fallback. Do not use private conversation content, protected-attribute inference or popularity scoring.

**Example:** An Arabic speaker learning Russian is introduced to a Russian speaker learning Arabic with shared interests in literature and nature. They see only permitted information, independently accept, and receive a private room plus an optional opening question. Declining does not disclose the reason to the other person.

### 3.2 Matching states (proposed domain model)

`queued -> candidate_reserved -> offered -> accepted_by_one -> mutually_accepted -> active`  
An offer may become `declined` / `expired` / `cancelled`; eligible requests can be requeued. An active connection may become `ended` or `blocked`. Model individual and circle consent explicitly; membership creation is atomic and never inferred from mere presence.

## 4. Partner spaces, permanent circles and gatherings

- [ ] **CIR-01 (Core)** — Open a persistent private partner space for every mutually accepted partnership, with chat history, recurring questions, shared goals, activities and permitted progress.
- [ ] **CIR-02 (Core)** — Form stable circles targeting five people practicing the same language. V3 depicts a circle beginning with three confirmed members and filling toward five; show true capacity and membership progress. Use explicit joining consent and avoid duplicating membership. Never insert an AI persona as a human member.
- [ ] **CIR-03 (Core)** — Support asynchronous circle chat, members' names/avatars according to permission, prompts, replies, shared vocabulary and goals. Do not require all members to be online simultaneously.
- [ ] **CIR-04 (Core)** — Allow members to mute, leave and report; provide fair inactive-member replacement after appropriate transparency and a grace period. A quiet member's seat is not removed simply because of inactivity, absence or reasonable pauses. Define replacement policy through the pilot.
- [ ] **CIR-05 (Core)** — No unsolicited private DMs between members; a separate private connection requires mutual acceptance. Resolve block conflicts without forcing contact, exposing private reasons, or allowing rematching of blocked users.
- [ ] **CIR-06 (Expansion)** — Schedule gatherings with timezone-aware display, reminders and RSVP (Yes/Maybe/No); allow facilitators/rotating hosts and asynchronous participation. Show attendance and session plan. Example plan: 10 minutes a word each, 15 minutes pairs, 20 minutes all together. Provide next-time/last-time context and editable agenda.
- [ ] **CIR-07 (Expansion)** — Enable optional shared language challenges, reading progress, group discussion, word games and cooperation; accessible to quieter or absent participants. Shared goals must be optional and non-punitive.
- [ ] **CIR-08 (Expansion)** — Offer Instant Practice / Talk now: temporary one-to-one or small rooms of two to five available eligible learners, text or voice, optionally time-boxed. Honor preferences, safety controls and consent; allow mutual conversion to an ongoing connection. Don't display a false count of available users.

**Acceptance:** Users can form a circle from three accepted members, grow to five, post asynchronously, invite/replace safely, and leave without losing permitted personal learning data. A non-member cannot read the room, including via WebSocket or media URL.

## 5. Talk — communication and conversation engine

- [ ] **COM-01 (Core)** — Provide persistent real-time partner and circle messaging via the Talk tab. Support text, Unicode, emoji, mixed languages, message timestamps, history pagination and unread state. Asynchronous replies work independently of live presence.
- [ ] **COM-02 (Core)** — Support replies to messages, delivery/failed/pending states, durable storage, acknowledgements and retries without duplicate display. Offline messages remain in a local outbox and send once connectivity returns; explicit cancellation, failure recovery and reconnect/backfill are required.
- [ ] **COM-03 (Core)** — Show people and rooms by meaningful context: active partner, circle, latest unread message/voice note, upcoming gathering, temporary practice availability. Show local time/presence only at safe, permitted precision. Avoid vanity stats and unconsented activity surveillance.
- [ ] **COM-04 (Core)** — Provide immediately available conversation starters after a match, daily/weekly questions in both the target and understood language when appropriate, and prompts adapted to shared interests and proficiency. Explain topics naturally; allow skipping or changing topics.
- [ ] **COM-05 (Core)** — Deep Talk: curated and/or generated cards about life, culture, values, dreams, experiences, books, philosophy and hypothetical situations. Offer casual conversations, debates, storytelling and cultural exchange. Never force sensitive disclosure; allow a soft decline.
- [ ] **COM-06 (Core)** — Allow translation of a selected message on demand and a private Spark assistant for corrections, expression and relevant follow-up questions. See Section 7 for exact boundaries and behaviour.
- [ ] **COM-07 (Core)** — Provide discoverable mute, leave, report and block actions in every room; do not require a report to block. Clearly distinguish muting notifications from ending membership/contact.
- [ ] **COM-08 (Core)** — Notifications for allowed messages, introductions and reminders; honor quiet hours, category switches and room mutes, local time and revoked notification tokens. Notification previews must follow privacy preferences.
- [ ] **COM-09 (Core/Expansion)** — Text is required at MVP; add asynchronous voice notes, playback, optional consent-based transcripts and relevant accessibility support as a staged priority. Permit text alternative to voice. Secure upload/download, size and duration validation, playback controls and failure recovery.
- [ ] **COM-10 (Expansion)** — Optional voice/video calls, with explicit join/accept, camera/mic permissions, mute, leave, connection recovery and safety actions; no automatic recording/transcription. Video remains optional and never replaces an accessible text option.
- [ ] **COM-11 (Expansion)** — Optional scheduled/session summaries, session timer, language switching or balanced turn-taking assistance. Recaps may only process conversation context with the appropriate permission, and users control whether to retain or share them.

## 6. Explore — collaborative learning, activities and progress

The Explore tab extends human relationships rather than becoming an unrelated lesson marketplace. Its activities work alone, with a partner or with a circle where appropriate.

- [ ] **EXP-01 (Core)** — Present curated weekly challenge, Deep Questions, saved Words and "Our journey". Introduce Read, Stories and Play progressively. Avoid excessive UI explanations and competition.
- [ ] **EXP-02 (Core)** — Personal vocabulary notebook: save words from conversations, translation, AI correction and reading; show original text, language, meaning, context and pronunciation/transliteration where appropriate. Edit/remove saved terms, organize by target language, and allow export under account policy.
- [ ] **EXP-03 (Core)** — Review saved words with card flip, Again / Got it and level-appropriate recall exercises. Use a simple review schedule initially, and adapt based on explicit review outcomes. No public ranking.
- [ ] **EXP-04 (Core)** — Show private progress and relationship milestones (first hello, first gathering, first voice note, first book, weeks, talks, words) with Me / Partner / Circle views subject to permission. V3: moments, not streaks; pausing loses nothing. Personal progress is private by default, not exposed to a partner or group unless explicitly shared.
- [ ] **EXP-05 (Expansion)** — Reading catalogue filtered by language/dialect, level, estimated length, format (short, stories, poetry, audio where licensed). Show source/author, accessible metadata, time estimate and content rights. Recommend relevant texts from declared interests and reading history with opt-out; do not fabricate titles or metadata.
- [ ] **EXP-06 (Expansion)** — Read alone, invite partner to read together, invite circle or vote on next book. Explicit invitations, decline/skip, reading-now/finished states and independent chapter progress. Keep each reader's pace; prevent spoilers beyond their current chapter, including discussion excerpts and notifications.
- [ ] **EXP-07 (Expansion)** — Reader supports chapter navigation, typography adjustment, inline word lookup, save to Words, contextual translation, highlighted-line discussion/marginal notes, optional audio and end-of-chapter comprehension prompts. Generated questions are labeled AI and skippable; sharing an answer with the group is explicit. Only display books, excerpts, translations and audio for which the service has the required rights or suitable public-domain content; design mock titles do not imply licenses.
- [ ] **EXP-08 (Expansion)** — Play: cooperative stories, Guess, Roleplay, adventure/puzzles, cultural challenges, group challenges and vocabulary games. Example turn-based story: participants contribute one line using target words and pass the turn. Respect level, accessibility, asynchronous turns, and skip/exit; no penalties for a pause.
- [ ] **EXP-09 (Expansion)** — Stories: share and co-create appropriately scoped cultural or personal stories; allow optional prompts and consent-based partner/circle sharing, not a public feed.
- [ ] **EXP-10 (Expansion)** — Learning reports: optional analysis of user-authorized work, language goals, vocabulary and repeated mistakes; propose exercises and practice suggestions. Present a language level estimate only as an uncertain learning aid, not a certified assessment.
- [ ] **EXP-11 (Expansion)** — Optional pronunciation feedback and speech practice on user-submitted/consented audio; support dialects and understandable speech rather than judging accent, personality or nationality. Offer a correction, replay and explanation; stop capture when the task ends.

## 7. AI intelligence layer — core differentiator

Heloyu is designed around human-to-human interaction. AI is an enabling layer, not a public character or substitute partner. Two complementary subsystems are required: **Invisible AI**, which improves discovery and the platform's orchestration, and **Visible AI (Spark)**, which helps a learner communicate, learn and reflect. Invisible means unobtrusive, not undisclosed or exempt from privacy controls. Rules and conventional algorithms are preferable to an LLM when they solve the task reliably.

### 7.1 Invisible AI — platform intelligence

| ID | Capability | Requirement and privacy boundary | Stage |
|---|---|---|---|
| AI-I01 | Smart Matching | Use profile languages and levels, interests, availability, goals, communication preferences and permitted match outcomes to identify compatible people. Profile-based ranking can use a learned model later; matching never reads chats or private learning content. | Core rules; expansion ML |
| AI-I02 | Smart Circles | Group compatible learners around a shared language, compatible level, availability, members' preferences and capacity. Maintain stable circles, respect invitations, handle vacancies safely. | Core rules; expansion optimization |
| AI-I03 | Conversation Intelligence | Select relevant starter questions, daily topics and conversation formats using declared/shared interests and active target language. Context-sensitive follow-ups require explicit permission for the relevant conversation; matching receives none of that context. | Core prompts; contextual expansion |
| AI-I04 | Smart Activities | Select or generate shared activities, reading prompts, roleplays and games appropriate to proficiency, available time and participant preferences. Provide fallback curated activities; do not generate inappropriate or coercive prompts. | Expansion |
| AI-I05 | Personalisation | Recommend learning content and user-specific next steps from explicit goals, saved words, review outcomes and permitted activity signals. Use group-level signals only where authorized, and distinguish private suggestions from shareable content. | Core basic; expansion adaptive |
| AI-I06 | Smart Scheduling | Suggest mutually convenient times using stated availability, timezone, intended format and optional RSVPs. Avoid guessing private routines or using location tracking to determine availability. Do not book a gathering without consent. | Expansion |
| AI-I07 | Gentle Engagement | Detect ordinary scheduling/participation gaps using permitted operational data and offer optional reminders or useful conversation starters. Honor quiet hours, pause, opt-out and no-streak principles; do not optimize for addictive usage or penalize inactivity. | Core reminders; expansion suggestions |
| AI-I08 | Safety Intelligence | Use rules and approved classifiers/AI to identify spam, scams, harassment or abusive patterns in permissible data and prioritize moderation. Separate reported-content workflows from optional Spark help. No indiscriminate chat scanning or automated final high-impact judgment without an approved lawful, transparent safety policy and human oversight. | Core rules and reports; expansion classifiers |

- [ ] **AI-I09 (Core)** — Keep the ranking, safety and language assistance data flows separate with explicit purpose boundaries. AI consent does not grant matching access to private conversation content, and turning AI off does not disable essential matching or user-controlled safety tools.
- [ ] **AI-I10 (Core)** — Make automated outcomes observable using privacy-safe operational metrics: waiting time, acceptance, compatibility, fallbacks and evaluation outcomes. Provide product/admin review of the engine, versioned rules and experiments; never expose or infer sensitive personality/relationship categories without a specifically reviewed purpose and permission.

### 7.2 Visible AI — Spark, the private language assistant

Spark is always optional, identified as AI, marked in lilac, and shown only to the requesting user unless they choose to share or insert the generated content. The UI remains focused on the people in the room. No AI avatar appears as a chat participant.

- [ ] **AI-V01 (Core) — Smart Translation.** On demand, translate a selected conversation message, voice transcript (when available/authorized), greeting or permitted reading excerpt. Handle informal phrasing, slang, idioms, dialect, cultural context and mixed languages. Preserve meaning, tone, names and uncertainty rather than replacing the original message. Show source and translated text separately; optional literal/natural variants and short context notes. Do not silently translate/send messages.
- [ ] **AI-V02 (Core) — Private Corrections.** Suggest improvements to the learner's own writing (grammar, word choice, spelling, fluency, natural phrasing) discreetly. Highlight the change and provide a brief intelligible explanation at the learner's level, with optional examples. V3 affordances: **Use / Keep / Hide**. Apply only on user action; Keep retains the original; Hide dismisses the suggestion. Never shame, publicly score or notify the partner about mistakes. Do not overcorrect valid dialects or informal registers.
- [ ] **AI-V03 (Core) — Say it / Help Me Express.** Accept a user-authored idea in any supported language, selected target language and intended register (Warm, Casual, Polite). Generate natural candidate phrasing, optional translation and concise nuance. Let the user insert it into an editable composer ("Put it in my message"), never send automatically. Preserve the user's intended meaning, agency and authorship; don't fabricate personal facts.
- [ ] **AI-V04 (Core) — Conversation Starters.** Offer optional suitable opening questions, bilingual prompts and topic ideas when a match opens or conversation stalls. Use disclosed preferences or allowed context; allow new topics or skip.
- [ ] **AI-V05 (Core) — Go deeper.** Offer relevant follow-up questions that enrich the actual human conversation, rather than a canned chat script. For contextual suggestions use only authorized recent messages necessary for the request; provide non-contextual options when permission or context is unavailable. Never encourage pressure, manipulation or disclosure of sensitive information.
- [ ] **AI-V06 (Core/Expansion) — Personal Learning.** Use saved words, user-submitted practice and permitted learning history to generate recall exercises, examples and personalized practice suggestions. Basic vocabulary exercises are core; more comprehensive individual reports and adaptive learning follow validation. Label generated content and allow correction, deletion and dismissal.
- [ ] **AI-V07 (Expansion) — Speech Assistance.** Optional transcription, pronunciation support, word-level practice and user-approved summaries of speech. Ask for microphone access, show recording/transcription status, obtain relevant participant permission and follow retention policy. No covert recording, voice cloning or accent discrimination. Audio transcription is not a condition for normal voice messaging.
- [ ] **AI-V08 (Expansion) — Shared Reading and Play.** Generate level-appropriate chapter questions, context explanations, vocabulary suggestions, story turns, clues and cooperative activities from authorized content. Do not reveal spoilers, generate unlicensed book substitutes, insert fabricated facts about books or impersonate members. A generated question offered to a group is clearly marked and skippable.
- [ ] **AI-V09 (Core)** — Every visible AI suggestion offers a clear next action (use/insert, save when relevant, keep original, dismiss, regenerate or report an issue). Indicate that AI may be imperfect; preserve original content. Generated texts go into draft/preview state only.
- [ ] **AI-V10 (Core)** — Spark is optional in settings and consent flow. Turning it off disables proactive personal AI and context processing; necessary authorization for a user-invoked single-message action is separate and clearly presented. No unsolicited messages, blocking modals or default public corrections. Core messaging works without an AI account or successful model call.

### 7.3 AI service architecture and data governance

- [ ] **AI-S01 (Core)** — Build a modular backend Intelligence Layer with a Matching Engine, Circle/Recommendation Engine, Conversation Intelligence, Language Assistance, Learning Engine and Safety/Moderation interface. Keep deterministic matching/rules independent of external model availability.
- [ ] **AI-S02 (Core)** — Use an LLM provider abstraction (GPT/OpenAI is the discussed initial integration candidate, not an irrevocable vendor decision). Support replaceable model/provider configuration, structured typed outputs, model/prompt versions, feature flags, strict input/output validation and feature-specific limits. Check provider capabilities, terms and data processing before enabling production.
- [ ] **AI-S03 (Core)** — Route live user-facing translate/correct/express/follow-up requests through an authorized API and use bounded timeouts. Use Celery for asynchronous activity generation, authorized report generation, notification processing and suitable evaluation/aggregation work, with deduplication, retry budgets and dead-letter/failure handling. Send realtime completion events only to the authorized user or intended space.
- [ ] **AI-S04 (Core)** — Enforce a purpose-specific input allowlist before every AI call. Prefer the selected text and minimal language/context metadata; redact unnecessary identifiers, restrict context windows, reject inaccessible messages and do not send unrelated history, contacts, private fields or credentials. Obtain informed, granular permission for context analysis; a user's Spark preference alone is not blanket permission to process another person's private messages or recordings. Decide participants' consent rules before enabling contextual features.
- [ ] **AI-S05 (Core)** — Do not use conversations, transcripts, or private output to train Heloyu or a provider's models without a separately approved, informed opt-in and verified processing terms. Disable unnecessary retention and raw-content telemetry; protect authorized processing in transit and at rest; document processors, purposes and durations. Revoke consent for future analysis, cancel pending work, and delete retained AI artifacts according to deletion/retention policy.
- [ ] **AI-S06 (Core)** — Treat user text, translations, generated content and retrieved passages as untrusted data. Guard against prompt injection, cross-user exfiltration, unauthorized tool actions and disclosure of internal prompts/secrets. A model may suggest content only; it cannot change account state, send messages, execute purchases, approve matches or issue sanctions autonomously.
- [ ] **AI-S07 (Core)** — Provide quota and abuse controls by feature, user and system; cap context/output tokens, execution time, retries and daily cost. Cache only safe reusable non-private items (e.g. generic prompts) or appropriately isolated, consented user-specific content with TTL and invalidation. Do not let cache keys expose private content or return another user's suggestions.
- [ ] **AI-S08 (Core)** — When provider fails, times out or returns invalid data, keep the composer/message intact, show an unobtrusive retry/availability state, and fall back to curated prompts where suitable. Never pretend missing or stale output is a fresh translation. Independent messaging and matching must continue.
- [ ] **AI-S09 (Core)** — Evaluate multilingual accuracy, meaning preservation, level/register fit, dialect handling, hallucinations, unsafe suggestions, privacy leakage, refusal behaviour, latency, success rate, token use, cost and user satisfaction. Use representative EN/AR and expansion-language fixtures plus human evaluation; do not use real private chat logs as default test data. Review model updates against regression tests before rollout.
- [ ] **AI-S10 (Core)** — Log request type, model/version, latency, token usage, result status and anonymized operational identifiers as appropriate; no raw messages or model content in default logs. Admin cost monitoring and per-feature kill switches must not expose private chat content.

### 7.4 AI processing matrix

| Feature | Allowed default inputs | Output visibility | Processing pattern |
|---|---|---|---|
| Match / circle | Explicit profile, preferences, availability, permitted operational outcomes | Scoped introduction only | Rules / later ranker; asynchronous queue |
| Generic topics | Target level, shared declared interests, curated catalogue | Room or personal prompt as chosen | Cached catalogue / background generation |
| Translate | User-authorized selected message/excerpt, requested target language | Requesting learner | On demand |
| Correct / Say it | Learner's own selected draft or text, target level/tone | Requesting learner | On demand |
| Go deeper | Declared interests or properly authorized recent context | Requesting learner | On demand; non-contextual fallback |
| Learning practice | Saved words, explicit goals, permitted review data | Requesting learner | On demand / background |
| Reading / games | Licensed/public-domain content or authorized activity data and level | Authorized participants | On demand / background |
| Safety triage | Reported content and approved, disclosed safety signals | Restricted moderator workflow | Rules/classifiers with human review |
| Scheduling / reminders | Stated availability, time zone, RSVP, switches | Relevant participants | Background jobs |

**AI acceptance journeys:** (1) A user disables Spark and still matches, chats, reports and reviews existing permitted saved words. (2) A private correction is not visible via the other participant's UI, notifications, API or realtime feed. (3) A user selects Warm Russian phrasing; the result enters their draft without sending. (4) Matching input traces contain only permitted structured features, never chat-derived data. (5) A model outage does not block messages or introductions. (6) A malicious prompt embedded in text cannot retrieve another user's data or perform privileged actions. (7) Revoked consent prevents further context processing and invalidates affected pending jobs/artifacts as required.

## 8. Trust, safety and privacy

- [ ] **SAF-01 (Core)** — Publish clear community rules covering harassment, unwanted romantic/sexual solicitation, hate, threats, scams, spam, impersonation, abusive content and misuse of learning spaces. Explain allowed behaviour, reporting, enforcement and appeals. Keep adult launch policy explicit.
- [ ] **SAF-02 (Core)** — In every relevant surface, support instant block, report, mute and leave with accessible confirmation and accurate effects. A block prevents both users from contacting or being recommended to one another; enforce in APIs, queues, active rooms, notifications and cached visibility. Do not notify the person of a private mute or expose reporter identity.
- [ ] **SAF-03 (Core)** — Provide report categories, optional details and user-selected evidence with necessary access controls. Route issues to a moderation queue with severity and status; human review, documented reasons, proportionate actions, resolution communication where safe, audit records and an appeal channel. Safety staff use least privilege; no open-ended staff access to private chats.
- [ ] **SAF-04 (Core)** — Rate-limit registrations, auth attempts, match requests, outbound messages, uploads, AI and reports appropriately. Detect abuse and suspicious patterns through approved signals, while avoiding false punishment of legitimate learners. Apply human-reviewed safety restrictions where appropriate. _Partial (Phase 3.2, 2026-12-19): done — Redis rate limits with `Retry-After` on registration (per IP and email), sign-in (per account+IP, account, IP), code verification, refresh, recovery and OAuth; remaining — matching, messages, uploads, AI and reports (later phases), abuse detection and restrictions workflow (3.7)._
- [ ] **SAF-05 (Core)** — Verification (university/identity) is a signal only. Never market it as trustworthiness, identity certainty or a guarantee of safety. Avoid public popularity/reliability leaderboards. Evaluate reliability based on voluntarily agreed commitments, consistency and explicit feedback; do not penalize users for exercising safety controls, missing a session or unverified allegations.
- [ ] **SAF-06 (Core)** — Minimize profile disclosure, keep no public searchable people directory, allow per-field access control, and enforce room/membership permissions on reads, writes, invitations, previews, media and WebSockets. Avoid exact location exposure. Use scoped, short-lived media URLs and revoke access when feasible.
- [ ] **SAF-07 (Core)** — Maintain versioned consent records and clear controls for optional AI, contextual analysis, speech tools, notifications, verification and relevant data uses. Consent revocation must apply server-side, including queued jobs. Distinguish core service processing from optional processing; do not make AI consent a condition of participating. _Partial (Phase 3.2, 2026-12-19): done — versioned legal documents and append-only consent records for Terms and Privacy at sign-up and eligibility; remaining — optional-processing consents, revocation and history UI (3.7)._
- [ ] **SAF-08 (Core)** — Define data retention/deletion by category, backup expiry, user-access requests, account deletion and export. Preserve only data required by an approved legal/safety retention policy; do not promise deletion from other participants' devices or legally retained evidence that cannot be guaranteed. Provide understandable status and avoid reusing deleted data.
- [ ] **SAF-09 (Core)** — Conduct privacy/legal review for operating jurisdictions (initially considering GDPR and relevant platform/age rules), contracts with processors, any biometric verification, speech recording and international transfers. Legal counsel or qualified review should establish lawful bases, privacy notice, acceptable consent model, retention and incident procedures before launch. This specification sets product objectives, not a conclusion of legal compliance.
- [ ] **SAF-10 (Core)** — Encrypt transport and sensitive at-rest data; implement authentication, role- and object-level authorization, secure session storage, secret management and audited moderation/admin actions. Do not claim end-to-end encryption unless implemented and reconciled with moderation and optional AI processing. _Partial (Phase 3.2, 2026-12-19): done — ES256 token verification against JWKS, immediate revocation (Redis denylist), account-status gates, refresh token only in the platform keystore, no passwords stored by Heloyu, secrets server-side only, log redaction, audit events for auth actions; remaining — role/object-level authorization for profiles and staff (3.6–3.8), at-rest encryption review, audited admin actions (3.8)._
- [ ] **SAF-11 (Core)** — Provide a safe support workflow, accessibility, appeals and account recovery. Define operational escalation and incident response plans before accepting public users; regularly evaluate moderation false positives/negatives across languages and dialects.

## 9. UI/UX — official Design V3

Source: `Doc/Heloyu — Design V3.pdf` (27 pages, 18 December 2026). Implement the official design rather than a generic social/chat template, and do not revert to the five-tab older Agora/Belong concepts. The demo profiles, counts, sample books, universities, schedules and waiting times illustrate layouts; production uses validated live data and actual rights/permissions.

- [ ] **UX-01 (Core)** — Three primary destinations: **People · Talk · Explore**. Profile/settings live behind the user's own avatar rather than a fourth/fifth tab. People handles connection/introductions and relationships; Talk handles rooms and conversations; Explore handles shared learning. Preserve navigation state appropriately.
- [ ] **UX-02 (Core)** — Implement the V3 visual principles: color identifies a person/role; people represented as bubbles with role colors and appropriately muted away state; clean icon-first actions, concise copy, generous readable space and meaningful visual hierarchy. Do not introduce follower/like metrics, endless feeds, swipe decks, fake presence or decorative badges. _Partial (Phase 3.1, 2026-12-18): done — reusable components for colour-coded person/role bubbles (avatar ring, away fade), icon-first buttons and chips, V3 spacing/hierarchy tokens; remaining — use in product screens (Phases 3.2+); **final V3 artwork required before each product screen is complete** (the design-system showcase uses temporary placeholders, approved 2026-12-19): illustrated portraits for profile/avatars (p. 27) and onboarding (pp. 3–8), state illustrations (p. 2), welcome artwork (p. 3) — source files not yet supplied._
- [ ] **UX-03 (Core)** — Shared design-token palette: Tangerine `#FF6A3D` (you), Deep teal `#0B5D57` (partner), Sun `#FFC93C`, Lilac `#B7A8FF` (AI only), Ink `#15161A`, Paper `#FFF7EC`. Use tested accessible foreground/background combinations; color is not the sole semantic signal. Figtree 400 for messages, 500 for notes, 700+ for labels; choose readable Arabic fallback where required and validate metrics. _Partial (Phase 2.1, 2026-12-18): done — V3 palette tokens and CSS variables, tested and used by mobile and admin; remaining — Figtree font loading, Arabic fallback font, contrast validation._ _Partial (Phase 3.1, 2026-12-18): done — Figtree 400/500/700/800 and IBM Plex Sans Arabic (proposed, swappable) loaded before the splash hides, font chosen per script run, Arabic line height ×1.25, WCAG contrast pairs tested; remaining — IBM Plex Sans Arabic provisionally approved (2026-12-19) pending visual review; brand Tangerine `#FF6A3D` preserved, with an accessible interactive variant `#DC5D38` (≥ 3:1 on white, paper, sand and lilac mist, tested) for the switch track; the switch *off* state (pebble, 1.3–1.55:1) and other light control outlines still need a design decision._
- [ ] **UX-04 (Core)** — Text first: typing and optional voice have equal dignity in the same room; camera/video is an explicit choice. Spark stays private, subdued and lilac, with visible AI attribution and clear control; never dominate the chat interface.
- [ ] **UX-05 (Core)** — EN/AR localization from the start. Arabic mirrors the layout, navigation and direction-sensitive icons, not just translated labels. Mixed-direction content retains correct script direction (English within RTL remains LTR; Arabic within English remains RTL). Handle punctuation, numerals, timestamps, text entry, message bubbles and accessibility reading order. UI locale is independent of practice language. _Partial (Phase 2.1, 2026-12-18): done — EN/AR switch with full RTL mirroring (I18nManager / `dir=rtl`), verified by Jest, Playwright and Maestro on the Android emulator; remaining — mixed-direction text, numerals/timestamps, product screens, independent practice language._ _Partial (Phase 3.1, 2026-12-18): done — mixed-direction text (`BidiText`: Unicode isolates, alignment from the first strong character), mirrored chevrons/tails/toggles, message-bubble tails by logical corner, verified on the emulator; remaining — numerals/timestamps, product screens, independent practice language._
- [ ] **UX-06 (Core)** — System states: loading, empty Talk, pending matching, partial circle, offline outbox, transient errors, retry, expired offers, denied permissions and AI unavailability. Preserve draft content through failures. Provide truthful feedback, functional empty-state actions and no placeholder claims of success. _Partial (Phase 3.1, 2026-12-18): done — reusable `ScreenState` (loading, empty, offline, error with V3 p. 2 copy and working actions) and `OfflineBanner` driven by NetInfo; remaining — the flow-specific states (pending matching, partial circle, outbox, expired offers, permissions, AI unavailable) and draft preservation in their features._
- [ ] **UX-07 (Core)** — Accessible touch targets, text scaling, readable contrast, screen-reader names and navigation, focus order, reduced motion/system preferences, understandable errors and alternatives to audio/video. Test both iOS/Android, small screens and EN/AR. Use semantic icons with accessible text alternatives. _Partial (Phase 3.1, 2026-12-18): done — components enforce ≥ 48 dp targets, accessible roles/names/states, reduced motion, 200% text scaling without clipping (verified on the Android emulator in EN and AR), tested contrast; remaining — iOS, screen-reader walkthroughs on a device, small-screen checks, product screens._
- [ ] **UX-08 (Core)** — Keep onboarding short and clear, actions reversible when feasible, and notifications gentle. Avoid cosmetic complexity, modal overload, unsolicited popups, manipulative retention patterns or automatic disclosures. No punitive streaks.

### 9.1 Screen coverage and design traceability

| V3 pages | Screen/flow | Requirements |
|---|---|---|
| 1–2 | Design system, loading, empty, offline, error states | UX-01–08, COM-02 |
| 3–9 | Welcome/auth, target languages/level, personal profile, rhythm, promises, optional campus/verification | ACC-01–10, SAF-05 |
| 10–13 | Matching progress, introduction, People home, first hello/waiting | MAT-01–10, COM-04 |
| 14–15 | Circle gathering, complete Arabic mirroring | CIR-03/06, UX-05 |
| 16–17 | Conversation, voice transcript, private correction, Say it/Go deeper | COM-01–09, AI-V01–05/07 |
| 18–19 | Talk room list, Talk now, mute/leave/report/block | COM-03/07, CIR-08, SAF-02 |
| 20 | Explore hub | EXP-01 |
| 21–23 | Reading catalogue, invite/details, chapter reader/discussion/AI question | EXP-05–07, AI-V08 |
| 24–25 | Cooperative play, vocabulary flashcards | EXP-02/03/08 |
| 26–27 | Our journey, granular profile and settings | EXP-04, ACC-10–12 |

## 10. Language coverage, acquisition and rollout

- [ ] **LAN-01 (Core)** — Configurable catalogue with canonical language IDs, native/display names, locale/script/direction, dialect relationships, CEFR/level mapping, feature availability, matching availability and waitlist status. Support selection/search of languages and dialects even where matching has not opened.
- [ ] **LAN-02 (Core)** — Separate interface localization, language-learning availability, AI-supported languages and matching-pool supply. Launch with English and Arabic interface localization; do not imply that every language/dialect supports every AI or communication feature immediately.
- [ ] **LAN-03 (Core)** — Offer waiting lists for insufficient-supply language pairs and circle languages; record email/account, languages, level, format and scope with permission. Notify users when the pool opens; transparent preferences and removal option.
- [ ] **LAN-04 (Proposed)** — Start acquisition with English/Arabic and evaluate Spanish, French, German and Russian as expansion pools, while supporting dialects (e.g. Modern Standard Arabic, Egyptian, Levantine) in the catalogue. Activate pools using compatible active demand, supply, moderation and quality evidence, not just registrations.
- [ ] **LAN-05 (Core/Expansion)** — University and program invitations, referral links and optional campus matching; attribution without exposing invitee identity or bypassing eligibility/consent. Universities and partner communities may be onboarded through verified administrators, subject to separate review of roles and visibility.
- [ ] **LAN-06 (Proposed)** — Recruit from universities, language communities, educational creators, Reddit, Discord and Facebook in accordance with community/platform rules. Start a pilot of about 100 users, expand toward 500 beta and 5,000 launch users only if supply, safety, capacity and retention justify it. No fabricated user counts.

## 11. Admin and commercial model

- [ ] **ADM-01 (Core)** — Secure internal Next.js administration dashboard with separate admin authentication/role permissions (proposed roles: support, moderator, operations, administrator). No direct exposure of database credentials or private model prompts. Enforce server-side permission checks and audit privileged actions.
- [ ] **ADM-02 (Core)** — Manage accounts, eligibility/restrictions, verification status, reports, appeals, moderation cases, match requests/queues, circle capacity, language availability/waitlists, referral/university configuration and operational health. Restrict access to evidence and essential fields by case/role; use aggregated views where possible.
- [ ] **ADM-03 (Core)** — Show anonymized funnel, reliability, safety, wait time, active circles, API/worker/queue health and AI feature usage/latency/cost/error data. No default inspection of conversation bodies, user AI drafts or learning notebooks. Tools for audited restriction, queue reprocessing, feature flags, disabling AI/provider features and incident support require appropriate safeguards.
- [ ] **ADM-04 (Expansion)** — Manage authorized reading/activities catalogue, licensing metadata, curated topics, language-level suitability, publication versions and corrections. Provide review before publishing AI-generated shared content where necessary.
- [ ] **MON-01 (Core)** — Keep the initial product free while validating meaningful exchange and product-market fit. Basic matching and communication, privacy and safety access remain free.
- [ ] **MON-02 (Expansion)** — Consider optional premium features: advanced AI practice/learning reports, pronunciation analysis, deeper personalized exercises, additional licensed content or advanced collaborative activities. Pricing and exact limits are unapproved; earlier discussion suggested testing EUR 9.99–14.99/month, not a committed price. Do not monetize private chats or sell personal data.
- [ ] **MON-03 (Expansion)** — If subscriptions are approved, integrate platform-compliant payment, backend entitlement verification, renewal/cancellation, restore purchases, refund/expiry handling and accessible pricing. Paid users do not bypass safety or gain unsolicited contact. Billing design/provider decisions need separate review.

## 12. Technical architecture

### 12.1 Foundation and stack

The existing Phase 2 plan and reported status establish the intended baseline. Check the actual repository, lockfiles, ADRs and runtime before changing versions or claiming any component is implemented. No new dependencies are implied without engineering validation.

| Layer | Baseline / intended technology |
|---|---|
| Mobile | React Native, Expo (CNG/development builds), TypeScript, Expo Router, iOS/Android; app scheme `heloyu`, bundle/package `com.heloyu.app` |
| Mobile state and UI | TanStack Query for server state, Zustand for appropriate local state, React Hook Form + Zod for forms, i18next/react-i18next and Expo localization, secure storage, SQLite for suitable local/offline data, design tokens, Expo Image and SDK-matched libraries |
| Admin | Next.js App Router, React, TypeScript, shared API client/tokens/localization |
| API | Python 3.12, FastAPI, Pydantic settings/validation, SQLAlchemy async, asyncpg, Alembic |
| Persistence | PostgreSQL, with transactional domain state and migrations; production backup/restore strategy |
| Realtime / caching | WebSockets; Redis for cache, rate limits, realtime fanout/queue coordination as suitable; PostgreSQL remains the source of truth for durable messages and memberships |
| Background work | Celery worker + beat using shared API code and Redis broker/backend as configured; no duplicate Python application |
| Media | S3-compatible private object storage; SeaweedFS locally with authentication; production storage provider not finalized |
| Mail | Mailpit local SMTP/testing; production provider not finalized |
| AI | Backend provider adapters, GPT/OpenAI integration discussed; evaluate model and speech providers separately. Never expose provider credentials to clients. |
| Voice/video | WebRTC/LiveKit candidate for later optional live sessions; provider, topology and recording policy not finalized |
| Notifications | APNs/FCM via appropriate mobile integration; frontend + backend permissions and token lifecycle |
| Tooling | pnpm workspaces, uv/locked Python deps, Docker Compose, GitHub Actions, Git, Makefile; WSL Android development toolchain with JDK 17 |

- [ ] **ARC-01 (Core)** — Maintain a modular monolith initially. Use cohesive modules for accounts/auth, profiles/preferences/languages, matching, partners/circles, messaging, AI/learning, content/activities, notifications/scheduling, moderation, admin, referrals/universities and later billing. Isolate domain logic, authorization, data access, event handling and external integrations behind typed interfaces; avoid introducing premature microservices. _Partial (Phase 2.1, 2026-12-18): done — modular monolith layout (`heloyu/modules/health`, `infrastructure`, `integrations`); remaining — business modules._
- [ ] **ARC-02 (Core)** — Mobile and admin call documented, versionable FastAPI endpoints via a shared client. Use validated request/response contracts, consistent error shape, pagination, idempotency where writes can be retried, and server-side authorization. Generate/validate API clients from OpenAPI when appropriate; prevent contract drift. _Partial (Phase 2.1, 2026-12-18): done — shared typed client; OpenAPI snapshot and contract tests prevent drift; remaining — error envelope, pagination, idempotency, server-side authorization._
- [ ] **ARC-03 (Core)** — Authenticate WebSocket connections, authorize subscriptions to each conversation, validate payloads and revocation, backfill after reconnect, handle ordering, ACK/retry and fanout. Persist messages before notifying clients. Bound connection counts and request size; no websocket-only durable state.
- [ ] **ARC-04 (Core)** — Use PostgreSQL transactions and constraints for mutual match acceptance, capacity, membership, message IDs, blocks and entitlements; use Redis for ephemeral state, queues/caching and coordination without treating it as permanent business authority.
- [ ] **ARC-05 (Core)** — Celery worker/beat run from the same Python package/API image with separate entrypoints. Use task schemas, durable status where required, timeouts, retry/backoff, idempotency, stale-input/consent rechecks, visibility scoping and failure recovery. Suitable tasks: matching queue jobs, notification delivery, activity/question generation, AI reports, media handling, cleanup; no background chat analysis without appropriate permission. _Partial (Phase 2.1, 2026-12-18): done — worker and beat share the package/image with separate entrypoints; heartbeat; tested through a real broker; remaining — task schemas, retry/backoff, idempotency, consent rechecks._
- [ ] **ARC-06 (Core)** — Use private S3 storage for authorized media, with size/type/content validation and object metadata; use short-lived authorized upload/download mechanisms, protection from malicious uploads, storage lifecycle and cleanup. No publicly readable private-media bucket. Use signed URLs only after object-level authorization.
- [ ] **ARC-07 (Core)** — Authentication/authorization: short-lived access credentials and appropriate refresh/session rotation/revocation, verified email and secure OAuth flows; store sensitive tokens in secure platform storage (not generic app preferences). Prevent account linking abuse, replay, brute force, CSRF where relevant, CORS mistakes and IDOR. Separate admin privileges and secrets. _Partial (Phase 3.2, 2026-12-19): done — 15-minute access tokens, rotating refresh tokens with reuse detection, verified-email linking, PKCE OAuth, brute-force limits, enumeration-safe responses, CORS allow-list, tokens in secure storage; remaining — IDOR suite across profile endpoints (3.6) and separate admin privileges with MFA (3.8)._
- [ ] **ARC-08 (Core)** — Notification processing is asynchronous, token-aware, scoped and respects mutes/quiet hours/privacy. Use transactional outbox or equivalent durable event/dispatch strategy where reliability is important; exclude private AI suggestions from other participants' notification payloads.
- [x] **ARC-09 (Core)** — Keep reusable platform-neutral TypeScript packages for client, design tokens and localization; do not import DOM/React Native dependencies into shared source packages. Each app owns its localization instance. Support strict type checks, consistent token use, generated or verified contracts and testable adapters. _Done (Phase 2.1, 2026-12-18): `packages/api-client`, `design-tokens` and `localization` are platform-neutral TypeScript; each app owns its i18n instance; strict `tsc`; OpenAPI contract tests; 100% package line coverage._
- [ ] **ARC-10 (Core)** — Architecture should permit later independent scaling of realtime messaging, matching/background workers and AI calls based on measured bottlenecks. Start simple and use ADRs for architectural changes rather than assuming a distributed architecture is necessary.

```mermaid
flowchart TD
  M[Mobile - Expo] --> A[FastAPI modular monolith]
  O[Admin - Next.js] --> A
  M <--> W[Authorized WebSocket gateway]
  W <--> A
  A --> P[(PostgreSQL)]
  A <--> R[(Redis)]
  A --> S[Private S3-compatible media]
  A --> Q[Celery task queue]
  Q --> B[Worker and Beat - shared API code]
  B --> P
  B --> R
  A --> I[Purpose-scoped AI intelligence layer]
  B --> I
  I --> T[Rules / ranker / curated topics]
  I --> L[LLM and speech provider adapters]
  B --> N[Email / push delivery]
```

### 12.2 Repository structure

```text
heloyu/
├── apps/mobile/             # Expo application
├── apps/admin/              # Next.js operations application
├── services/api/            # Single uv project and heloyu Python package
├── services/worker/         # Worker entrypoint instructions, shared api code
├── packages/api-client/     # Shared typed API contracts/client
├── packages/design-tokens/  # Shared design system
├── packages/localization/   # EN/AR and localization infrastructure
├── content/                 # Authorized reading/activities content
├── infrastructure/          # Docker, local authenticated S3 configuration
├── docs/                    # Setup, architecture, design, stack, ADRs, tests
├── Doc/                     # Original official Design V3 and archived docs
├── .github/workflows/ci.yml
├── compose.yaml
├── pnpm-workspace.yaml
├── Makefile
├── .env.example
├── AGENTS.md
├── README.md
└── requirements.md          # This working checklist (suggested repo location)
```

- [x] **ARC-11 (Core)** — Keep environment-specific config in validated settings; git-ignore `.env` and all real secrets, include safe `.env.example`, commit lockfiles, pin container versions, use non-root runtime containers and health checks. Local development publishes only required loopback ports; guard test databases from production/dev connections and keep credentials out of logs. Environment ports must be configurable (`API_PORT`, reported local 8001; earlier default 8000). _Done (Phase 2.1, 2026-12-18): Pydantic settings; `.env` git-ignored with safe `.env.example`; lockfiles committed; pinned images; non-root API image with healthcheck; loopback-only ports; configurable `API_PORT` (8001) and `TEST_*_PORT`; guarded test PostgreSQL/Redis (`services/api/tests/support/safety.py`)._
- [ ] **ARC-12 (Core)** — Keep liveness `/health` and readiness `/health/ready` (PostgreSQL/Redis checks), worker/beat heartbeat, structured privacy-safe logs and documentation. Docker Compose provisions Postgres, Redis, API, worker, beat, authenticated SeaweedFS and Mailpit locally. Preserve data through intentional restarts. Deploy production with managed secrets and separately reviewed infrastructure. _Partial (Phase 2.1, 2026-12-18): done — `/health`, `/health/ready`, worker/beat heartbeat, Compose stack with persistent volumes, documentation; remaining — logs are plain text, not yet structured or privacy-reviewed._

### 12.3 Domain/data requirements

Proposed entities (exact schema and naming to be finalized per module; design migrations and tests before implementation):

| Domain | Entities / data |
|---|---|
| Account and consent | users, auth identities/sessions, profiles, profile field visibility, verification status, consent records, device tokens, notification preferences, account lifecycle requests |
| Languages and preferences | languages/dialects, user languages/levels/goals, interests, user interests, matching preferences, timezone/availability, university membership and invite/referral attribution |
| Matching | match requests, eligible offers, acceptance decisions/expiry, partnerships, waiting lists, exclusions, safe operational ranking/feedback records |
| Circles and communication | circles, circle memberships, conversations, participants, messages, replies, delivery state, media, blocks/mutes, temporary sessions |
| Gatherings | gatherings, RSVP, timezone-aware schedules, agendas, invites and optional session participation |
| Learning/content | topics, activities, activity progress, reading titles/licensing, chapters, invitations, reading progress, notes/discussion, personal vocabulary, review history, goals, milestones, learning reports |
| AI | feature permissions, AI request/usage metadata, prompt/model versions, retained suggestions only where necessary and permitted, evaluation outcomes, feature quotas/flags |
| Safety and operations | reports/evidence, moderation cases/actions/appeals, audit records, incidents, notifications, support requests |
| Later billing | products/plans, subscriptions, verified entitlements, payment provider events (no raw card data) |

- [ ] **DATA-01 (Core)** — Every protected resource uses a stable identifier and explicit owner/membership access model. Distinct scopes for public catalogue, private user data, matched/close profile fields, conversation membership, moderator evidence and aggregate analytics. Never rely on UI filtering for authorization.
- [ ] **DATA-02 (Core)** — Use migrations, foreign keys, uniqueness, indexes and transaction isolation appropriate to data invariants. Test fresh and upgraded database migration paths. Use UTC for persisted instants and locale/timezone conversion for display/scheduling.
- [ ] **DATA-03 (Core)** — Define retention, soft/hard deletion, anonymization, export, backup expiry and permission changes for each table/object. Test deletion and caches/outboxes/job references across services; do not orphan private content or permit stale authorization.
- [ ] **DATA-04 (Core)** — Store no raw user credentials, biometric media beyond approved need, private AI payloads by default or provider secrets in application tables/logs. Audit privileged actions; redact sensitive content in telemetry and test fixtures.

## 13. Quality, reliability, accessibility and operations

- [ ] **NFR-01 (Proposed performance target)** — Core API responses below 500 ms under explicitly defined normal load (report percentile, traffic mix, concurrency, dataset and environment); near-real-time messaging. Measure p50/p95/p99, reconnect recovery and queue lag. Establish AI latency budgets separately; keep AI outside the critical path of sending text or matching.
- [ ] **NFR-02 (Proposed availability target)** — 99.9% availability after stable launch, subject to budget/service architecture. Define actual SLOs, error budgets, alerting, backup frequency, RPO/RTO and restore tests before production. Verify expected failure behaviour for API, DB, Redis, workers, provider and media failures.
- [ ] **NFR-03 (Core)** — Durable messages, ACK/idempotency and offline retry prevent loss or duplication; reliable recovery after reconnect/restart. Verify race conditions, multiple devices, message ordering, duplicate events and stale access permissions.
- [ ] **NFR-04 (Core)** — Security by design: TLS, encryption of sensitive stored data, least privilege, secret rotation, validated inputs, safe uploads, CSRF/CORS controls where relevant, dependency scanning, rate limits and authorization testing. Protect availability and prevent user enumeration where appropriate. Threat-model messaging, matching, AI, verification, media and admin before launch.
- [ ] **NFR-05 (Core)** — End-to-end localization and accessibility (UX-05/07). Support Unicode, bilingual content, Arabic layout mirroring, reduced motion, alternate text/audio interaction and assistive technologies; validate translations and mixed-script text. _Partial (Phase 3.1, 2026-12-18): foundation components, Arabic placeholder/translation parity test, mixed-script rendering; see UX-05/UX-07._
- [ ] **NFR-06 (Core)** — Monitor service health, request/error rates, active sockets, queue latency/retries, storage, DB capacity, safety backlog and AI cost/latency without storing private message content in logs. Provide incident response/runbooks, deploy rollback, disaster recovery and operational ownership.
- [ ] **NFR-07 (Core)** — Maintain reproducible local and CI environments, test documentation and clear ADRs. Keep secure development/test/production data and credentials isolated. No production private data in development, automated tests or model evaluations by default. _Partial (Phase 2.1, 2026-12-18): done — reproducible local environment, isolated test data and credentials, test documentation, ADRs; remaining — CI not yet executed on GitHub._
- [ ] **NFR-08 (Core)** — Scale according to evidence: page histories, index query paths, bound cache sizes, uploads, AI tokens and worker concurrency. Test realistic demand and use measured capacity to admit new language pools/beta cohorts. Retain accessible fallback when optional external services are unavailable.

## 14. Test infrastructure and quality assurance (Phase 2.1)

**Current context reported in earlier work:** Phase 2 delivered API health/readiness endpoints, Celery, Expo shell with EN/AR switch, admin shell and shared packages. Existing testing was thin (backend unit tests with mocked DB/Redis, one mobile Jest/RNTL test, three shared-package tests, no admin suite, integration/contract/E2E or coverage gates). CI did lint/types/unit tests/build and Compose smoke. Phase 2.1 strengthens testing before business features. Check the repository to confirm current status; do not redefine or discard an already-approved detailed Phase 2.1 plan.

- [x] **TST-01 (Core)** — Establish a reproducible testing architecture with separately configured, isolated PostgreSQL, Redis and other required integration services, safe ephemeral fixtures and teardown. Refuse test operations against production/dev data. Support clean test runs locally and in CI. _Done (Phase 2.1, 2026-12-18): `compose.test.yaml` (separate project, tmpfs, own ports); guarded `make test-db-reset`; rollback/cleanup fixtures; `scripts/with-test-env.sh` tears down on pass or fail; dev data verified unchanged after all runs._
- [ ] **TST-02 (Core)** — Python unit tests for domain rules, auth/permissions, settings, API validation, AI adapters and Celery tasks (mock external services where appropriate); integration tests against real isolated database/Redis, migrations, queues and storage. Use pytest/pytest-asyncio and meaningful coverage reporting. _Partial (Phase 2.1, 2026-12-18): done — pytest/pytest-asyncio unit tests and real PostgreSQL/Redis/Celery/migration integration tests; 100% backend coverage; remaining — domain, auth and AI adapter tests (no such code yet); storage integration._
- [ ] **TST-03 (Core)** — Mobile tests with Jest/React Native Testing Library covering EN/AR RTL, onboarding, permission errors, matching, request consent, offline behavior, messaging, private AI, accessibility and settings. Add realistic native end-to-end tests (Maestro candidate) for core journeys as the product UI is available. _Partial (Phase 2.1, 2026-12-18): done — Jest/RNTL including EN/AR RTL; Maestro EN↔AR flows on the emulator; remaining — onboarding, matching, offline, messaging, AI, accessibility (features not built)._
- [ ] **TST-04 (Core)** — Shared TypeScript package tests for typed client/schema, localization tokens/messages and design token contracts. Admin unit/component and integration/E2E tests (Playwright candidate), including permission boundaries and case/audit workflows. Tools should be chosen/verified in Phase 2.1 rather than introduced arbitrarily. _Partial (Phase 2.1, 2026-12-18): done — shared package tests; Playwright admin E2E (EN/AR, redirects, API down); remaining — admin unit tests, permission boundaries, case/audit workflows._
- [ ] **TST-05 (Core)** — Add API contract tests against OpenAPI and client validators, version checks, error envelopes and realtime payload schemas. CI fails on breaking unreviewed contract changes, failing tests, lint/types/build or approved coverage threshold violations. _Partial (Phase 2.1, 2026-12-18): done — OpenAPI ↔ client contract tests (static and live); CI gates defined; remaining — version checks, error envelopes, realtime schemas; CI unverified on GitHub._
- [ ] **TST-06 (Core)** — Verify security/privacy through authorization-matrix tests, blocked users, hidden-profile field access, scope violations, cross-user media access, websocket subscription/revocation, AI prompt injection/data separation, consent revocation, deletion/export and admin audit cases. Include abusive/invalid input and concurrency cases. Validate match engine receives no message or transcript content.
- [x] **TST-07 (Core)** — Standardize commands via Makefile and repo scripts (`make lint`, `make typecheck`, `make test`, `make check`, plus documented unit/integration/contract/E2E/coverage targets). Add permanent engineering rules to `AGENTS.md` and test/run documentation. Coverage thresholds must be explicitly configured and justified; prioritize critical paths rather than maximizing superficial line coverage. _Done (Phase 2.1, 2026-12-18): Makefile targets `test-unit`, `test-integration`, `test-contract`, `test-mobile`, `test-admin`, `test-mobile-e2e`, `test-e2e`, `test`, `coverage`, `check`; root `AGENTS.md` with precedence headers in nested files; `docs/testing.md` documents and justifies the 80% gates._
- [ ] **TST-08 (Core)** — CI runs lockfile-based installs, lint, formatting checks, strict types, tests, coverage/contract gates, admin builds and Compose validation/smoke. Stage platform-dependent native E2E and performance tests with appropriate runners. Record test evidence; do not claim passed tests not executed. Gate merges/releases on relevant suites with no silent skips. _Partial (Phase 2.1, 2026-12-18): done — CI workflow with lint, format, types, coverage, contract, admin E2E, build and Compose jobs; no silent skips; remaining — not yet run on GitHub; native E2E and performance runners._
- [ ] **TST-09 (Core)** — Test EN/AR end-to-end with both writing directions, actual native/emulator behaviour where available, screenshots or visual review, screen reader and text resizing, poor networks, backgrounding and reconnect. Keep original input/drafts intact through errors. _Partial (Phase 2.1, 2026-12-18): done — EN/AR verified in both directions on the Android emulator via Maestro; remaining — screen reader, text resizing, poor network, backgrounding, screenshot review._
- [ ] **TST-10 (Core)** — Version AI prompts, evaluate curated multilingual examples and compare before/after model/provider updates. Use mocks for deterministic CI and a bounded separate provider evaluation with synthetic/public fixtures and budget controls. Include privacy, abusive outputs, dialect errors, response validation, failure/timeout and fallback tests.

## 15. Development roadmap and release gates

Subsequent phase numbering is proposed sequencing. Keep small, independently testable feature slices. Update this checklist with evidence, not optimistic status. No public release before core trust/safety gates.

| Phase | Deliverables and gate |
|---|---|
| 1 — Development environment | Complete: tools, local WSL/Android setup, account/credential handling. |
| 2 — Foundation | Complete and validated (2026-12-18): monorepo, Expo, FastAPI/Celery, Next.js admin, shared packages, Compose, health, localization shell, CI/docs. Official Design V3 retained. No business features implemented. |
| 2.1 — Quality foundation | Complete locally (2026-12-18): isolated test stack, 99 automated tests/flows passing, coverage and contract gates, standard Make targets, CI workflow, `AGENTS.md`, `docs/testing.md`. GitHub Actions not yet run; awaiting approval before Phase 3. |
| 3 — Accounts and core safety | Authentication, language catalogue, onboarding, preferences, granular visibility, consent, settings, block/report, initial moderation/admin. Verify V3 flows in EN/AR. |
| 4 — Matching and persistent rooms | Scope, queue, reciprocal offers/consent, partner rooms, circle formation, waiting list and replacement policy. Validate data and safety invariants under concurrency. |
| 5 — Talk and core learning | Realtime/asynchronous text with offline delivery, prompts/deep talk, notification preferences, Words and initial journey. Verify complete human exchange end-to-end. |
| 6 — Spark AI | Translation, correction, Say it, Go deeper, basic vocabulary exercises, feature privacy and cost controls plus provider fallback/evaluation. Integrate incrementally alongside relevant features in Phase 5 if necessary. |
| 7 — Pilot / beta | Pilot in carefully seeded language pools, test matching, participation, moderation, AI quality, accessibility, privacy, load/availability, backups and recovery. Iterate before wider release. |
| 8 — Collaborative expansion | Voice notes/transcripts, gatherings, instant practice, reading, Stories/Play, optional voice/video, learning reports, adaptive AI/ranking. Sequence by learning value, rights, privacy and operational readiness. |
| 9 — Scaled launch / sustainability | Add proven language pools and university partners, scale services by demand; validate optional premium offering separately. |

### 15.1 MVP acceptance checklist

- [ ] **REL-01** — First-run welcome/sign-in, adult eligibility, languages/level, profile, interests, scope, preferences and clear consent operate with optional university/photo/verification skip paths.
- [ ] **REL-02** — Eligible users queue, receive scoped compatible introductions, mutually accept, start durable partner rooms or join persistent circles; decline/expire/requeue and block rules work; waiting states are truthful.
- [ ] **REL-03** — Capable of end-to-end text and asynchronous exchange, delivery/history/unread state, reconnect and safe offline retry; meaningful starters and Deep Talk cards; notification controls and quiet hours.
- [ ] **REL-04** — Spark provides selected-text translation, private corrections, user-controlled expression and follow-up suggestions; user can turn off/discard; matching never receives chat-derived data; no AI failure prevents ordinary chat.
- [ ] **REL-05** — Vocabulary saving/review and initial journey milestones deliver ongoing learning value; no manipulative streak pressure.
- [ ] **REL-06** — Reporting/blocking/muting/leaving, privacy/consent settings, export/deletion, moderation review/audit/appeal, language waitlists and referral tracking work; no unauthorized access to private profile, message, metadata, AI or media.
- [ ] **REL-07** — Official V3 three-place UX, EN/AR RTL, accessible controls and loading/empty/offline/error states are tested on relevant devices; no dummy data exposed as actual availability.
- [ ] **REL-08** — CI, integration/E2E/contract/security tests, backup/restore, measured performance and monitoring meet approved targets. Data processor, privacy, licensing, age/safety, app-store and launch operational reviews completed.
- [ ] **REL-09** — Pilot validates real repeat participation and quality; no pretending all advanced features are present. Shared reading, advanced games, live calls, temporary instant matching and subscriptions may be deferred until core engagement is validated.

## 16. Product success metrics and research

Track privacy-respecting, aggregated metrics; define cohort, time window, denominator, exclusions and minimum sample size before comparisons. Do not use engagement metrics to pressure users or penalize people for exercising safety controls.

| Metric | Proposed baseline/definition to validate |
|---|---|
| Matching success | 80% of eligible queued users obtain a suitable offer within a defined cohort window |
| Offer acceptance | 70% acceptance goal; measure single-side and mutual acceptance separately |
| Time to match | Match within 24 hours aspiration; monitor distribution per language/scope and supply |
| First meaningful exchange | Mutually agreed behavioural proxy (e.g. both send messages in an accepted room); do not read message content for matching or analytics by default |
| Day-7 / day-30 return | 40% / 25% provisional cohort retention targets; define meaningful activity and respect paused users |
| Weekly active circles | 70% provisional; measure meaningful participation with denominator/definition agreed |
| Continuity and practice | Repeat participation, partner/circle continuity, user-reported value, voluntarily completed sessions, saved/reviewed words |
| Safety | Reports and resolution times, recurrence, block/leave effectiveness, appeal outcomes, false positives/negatives; do not equate fewer reports with greater safety |
| AI quality | Human evaluation by language/register, successful requests, user-reported errors, voluntarily accepted suggestions, opt-outs, latency, cost and privacy regression rate |
| Reliability | Availability, latency percentiles, duplicate/lost-message incidents, queue age, failed notifications, crash rate |

Run an initial two-week pilot and seek qualitative feedback on comfort, match relevance, sustained conversation, learning, culture, accessibility and AI usefulness. Reassess targets and acquisition before scaling; the earlier numeric targets are hypotheses, not results or promises.

## 17. Open decisions and explicit non-goals

### Decisions requiring validation or approval

- [ ] **DEC-01** — Final matching weights, concurrency/active partnership limit, offer TTL, scope expansion, fairness rules and circle inactivity/replacement policy. V3 starts a partial circle at three and targets five; details must be finalized.
- [ ] **DEC-02** — Eligibility/identity/liveness provider and age-assurance method, verification data retention, permitted campus data and granular "Close" visibility semantics; seek qualified privacy/legal review.
- [ ] **DEC-03** — AI model/provider selection, context consent model for all participants, speech/call permissions, quotas, per-feature costs, provider retention, language evaluation thresholds and prompt lifecycle. Decide handling of safety classifiers separately from optional Spark consent.
- [ ] **DEC-04** — Production deployment/cloud, mail, media, push and optional voice/video providers, load assumptions, SLO percentiles, RPO/RTO, backup policy and incident ownership. Choose from actual budget and workload.
- [ ] **DEC-05** — MVP rollout geography/language pairs, opening thresholds, precise pilot metrics, user acquisition plan, and which Explore/voice features to stage before/after beta.
- [ ] **DEC-06** — Reading rights/license sources, moderation and content review workflows, content accessibility, community governance and public launch readiness.
- [ ] **DEC-07** — Pricing, entitlements and paid/free feature boundaries beyond the agreed free core, after actual product-market evidence.
- [ ] **DEC-08** — Coverage threshold details, E2E runners and release gating according to the final Phase 2.1 plan; exact package versions follow the repository's tested lockfiles rather than this specification.

### Non-goals

- No public people directory, following, cold DMs, swipe-to-date experience, public popularity feed, follower leaderboard or gamified obligation to maintain streaks.
- No AI fake partner, autonomous messaging, covert recording, forced AI assistance, private-chat analysis for matching, or public AI correction of learners.
- No forced camera/mic, public identity exposure, automatic broadening of hard matching preferences, forced personal disclosure, or paywalls for safety controls.
- No assumption that reference artworks, example universities, books, portraits, user counts or wait times in prototypes represent live production resources or licensed content.
- No commitment to premature microservices, model training, provider lock-in, all languages at launch, or paid subscriptions before validation.

## 18. Sources and precedence

1. **Heloyu — Design V3.pdf**, 18 December 2026, 27 pages — official product UI/UX and interaction reference (especially pages 1, 7, 10–19, 20–27). Repository path: `Doc/Heloyu — Design V3.pdf`.
2. **language_platform_requirements.pdf**, 8 December 2026, 7 pages — original product/software requirements, matching, circles, conversation, learning, safety, technical stack and experimental targets. Older five-tab navigation and optional streak language are superseded by V3.
3. **Heloyu — Phase 2: Project Foundation and Initialisation** (saved as `Pasted markdown(5).md`, 18 December 2026) — architecture and tooling baseline; implementation status must be checked against repository.
4. **Phase 2.1 — Testing infrastructure and quality assurance** — recent testing context and quality goals available in conversation; use the full approved phase plan in the repository when available.
5. **Current Heloyu AI discussion** — human-first AI, Invisible AI (matching/circles, conversation/activity intelligence, recommendations, scheduling, engagement and moderation), and Visible AI/Spark (translation, correction, expression, starters, follow-ups, personalized learning), consolidated with V3's explicit privacy boundary.

The functional behaviour from these sources is consolidated as requirements. More detailed acceptance criteria, AI security/data-minimization controls, domain-state names, operational gates and phase ordering were elaborated to make the specification implementable; they are not claims of independently approved decisions or completed work. Where prior conversation details were not available, unresolved choices are identified rather than invented as settled policy.
