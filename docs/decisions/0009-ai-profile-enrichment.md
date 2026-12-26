# ADR 0009: Optional AI help with the matching profile, and its privacy

- Status: consent and input scope superseded by ADR 0014 and notice introductions-3. Historical decisions follow.
- Requirements: MAT-12, MAT-13, AI-S02 to AI-S10 (the parts that apply before rooms and messages)
- Brief defaults applied: opt-in, off by default, its own consent separate from Spark
- Open before production: OpenAI's terms and data region, and a legal review of the consent text

## Context

Free-text answers ("what do you enjoy talking about?") say more than chips, but matching can't compare
sentences in two languages and many dialects. A language model can turn them into tags from fixed lists.
That sends a person's own words to a third party. It must be their choice, it must never be required, and
nothing the model writes may reach anyone else or be trusted blindly.

## Decisions

1. **A separate, optional consent.** `ConsentKind.AI_PROFILE` is distinct from `AI_ASSIST` (Spark). It is
   off by default, asked once after the questions with two equal buttons and nothing pre-chosen, and can be
   changed in How we match you or in the privacy consents. Saying no loses nothing. Matching works the same
   from the structured answers (MAT-13).
2. **An allowlisted input.** Only the target language, its level and the three text answers are sent.
   "Not sure yet", choice answers and every identifier stay on the server. E-mails, links, handles and phone
   numbers are scrubbed first, and the app asks people to leave them out.
3. **Fixed, versioned vocabularies.** The model returns only values from four lists (topics, communication,
   motivations, partner preferences; version 1), with limits per list. An empty list means "unknown". No
   list contains a protected attribute, so health, religion, politics, ethnicity, sexuality, gender, age
   and looks cannot be returned. Anything outside the schema is refused and nothing is stored. No model
   text is ever shown to anyone, the owner included: only list values with our own translations.
4. **Answers are untrusted data.** The instructions say so. There are no tools, the schema is strict, the
   output limit is 400 tokens, the timeout is 20 s and the SDK does no retries of its own.
5. **Durable jobs keyed by input.** A final answer or an opt-in computes the input and its SHA-256 in the
   request's transaction. If the stored row names another input, it becomes `pending` (old tags cleared),
   and the task is enqueued after commit. A five-minute beat sweep enqueues anything missed and anything
   whose worker died (expired lease). A job takes a short lease, calls the provider outside any
   transaction, then stores the result only if the row still names the same input, consent still stands
   and the account is still active. Otherwise the result is discarded.
6. **Bounded cost and a way to stop.** There are three attempts, with backoff of 2 min, 15 min and 2 h;
   after that the state is `failed` and the answers are used. Caps are 4 calls per person per day and 500
   for everyone, counted in Redis. Without Redis the caps fail closed and no call is made. Calls stop with
   `AI_PROFILE_PROVIDER=off` (the default outside Compose) or with the staff pause switch
   (`feature_switches`), and pending work resumes when it is turned back on.
7. **Corrections stick.** A removed tag is kept as `category:value` in `removed` and filtered out of every
   later result. Undo restores it.
8. **Withdrawal deletes.** Turning it off deletes the row at once, which also cancels a pending job and
   makes a job in flight discard its result. Account deletion removes the row through the privacy
   inventory. The export includes the tags and leaves out the input hash and lease.
9. **The provider.** The `ProfileEnricher` protocol has two implementations. `FakeEnricher` is
   deterministic keyword matching for development, CI and every automated test, with switches to simulate
   an outage or bad output. `OpenAIEnricher` uses the Responses API with Structured Outputs, `store=False`
   and model `gpt-6-luna` (checked on OpenAI's models page on 2026-12-22). `store=False` does not remove
   OpenAI's abuse-monitoring logs (up to 30 days by default), so the consent text says the request may be
   kept for up to 30 days and never promises that nothing is kept. The key is server-only.
10. **Logs carry no content.** Runs log the outcome, model, latency and token counts. A marker test proves
    that answers never appear in logs.

## Consequences

- Matching (4.3) reads stored tags only and never calls the provider. A test proves zero calls during
  matching.
- End-to-end runs see suggestions only once the test stack has a worker (brief §2.6).
- Changing a list or the prompt means bumping `vocabulary.VERSION` or `PROMPT_VERSION`. Rows keep the
  versions they were made with.
- The capped evaluation against the real provider ran only if a key was present. In Phase 4 none was, so
  it is reported as not run.

## 4.5e learning motivation

Only the owner's selected reasons count for matching. The written reason lives once in the motivation answer. It can supply the owner-reviewed page and the Why line under that line's visibility choice. Home country and gender stay outside the AI input.

Notice introductions-3 includes talk style and motivation choices and cleaned words. They precede generation. One three-second budget covers the question, three unfinished starters and moderation. Any failure replaces the whole result with a reviewed question and fixed examples.
