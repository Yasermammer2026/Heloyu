# Design direction

**Official reference: [Heloyu — Design V3](../Doc/Heloyu%20—%20Design%20V3.pdf)** (27 pages, `Doc/Heloyu — Design V3.pdf`).

`Doc/archive/Language Exchange Platform_v1_final (superseded, Belong).pdf` is the earlier 48-page "Belong" direction. It's kept for reference only and is **superseded** by V3; where they differ, V3 wins.

**Proposed refinement (awaiting approval):** [design/refined-v3.md](design/refined-v3.md) records the UI refinement of every implemented screen ([ADR 0008](decisions/0008-visual-refinement.md), audit in [design/ui-audit.md](design/ui-audit.md)). It adds tints, motion and illustrations on top of V3. It does not change V3, which remains the official reference.

## Taken from V3 so far

Only what the foundation needs. Screens and components come in the UI phases.

| Token     | Value     | Meaning in V3                       |
| --------- | --------- | ----------------------------------- |
| Tangerine | `#FF6A3D` | you                                 |
| Deep teal | `#0B5D57` | your partner                        |
| Sun       | `#FFC93C` | highlight                           |
| Lilac     | `#B7A8FF` | AI: always marked, always optional¹ |
| Ink       | `#15161A` | text                                |
| Paper     | `#FFF7EC` | background                          |

- **Type:** Figtree. 400 for messages, 500 for notes, 700+ only for labels ("Bold to call. Light to talk and read.").
- **Navigation:** three places, People · Talk · Explore. "You live behind your own face" (profile is reached from your avatar).
- **Text first:** typing and speaking have the same weight; video is a choice.
- **Mirrors:** "Arabic flips the whole app, not just the words." English text inside an Arabic layout stays left-to-right.

These live in `packages/design-tokens` and `packages/localization`. Font loading is deferred to the first UI phase.

¹ V3 adds "only for you". Requirements v1.2 §7.2 (23 December 2026) shares Spark's topics and go-deeper
questions with the whole room, so Heloyu no longer promises that; translation, corrections and Say it stay
private.

## Deliberate differences from V3

| V3                                           | Heloyu                                                                         | Why                                                                                                                                                                                                                                                                                                                                  |
| -------------------------------------------- | ------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| p. 27 Settings: "Spark AI · Only you see it" | "Spark AI · Optional AI help" / «Spark AI · مساعدة اختيارية بالذكاء الاصطناعي» | CIR-09, requirements v1.2 §7.2: Spark's shared topics and go-deeper questions will be seen by every room member (Phase 6), so "only you" would become untrue. The new line stays true. The onboarding line "Matching never reads chats" is unchanged. A localization test keeps any Spark text from claiming "only you" in EN or AR. |
