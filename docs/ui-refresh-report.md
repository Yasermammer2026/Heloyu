# UI refinement milestone: report

Status: **submitted for approval** (2026-12-21). Not Phase 4: no new features, no backend or API contract changes.

Scope: every implemented mobile screen (EN and AR) and the admin's styling. Design V3 stays the official reference and is unchanged. This milestone is a proposed refinement of it.

## 1. Refined mobile app

- **Home** is a calm personal hub built from data the app already had:
  - greeting by name;
  - the language being practised, with its level;
  - an honest "Introductions open soon" card, with a paused notice when matching is paused;
  - Campus status when active;
  - profile progress ("Lines filled in");
  - entries to profile and settings.
  - There is no tab bar.
- **Sign-out** moved from the old signed-in placeholder into the settings list on the profile screen. Same actions, same ids.
- **Codes:** e-mail verification and the Campus code use six code cells. These sit over one real text field, so paste, autofill and screen readers work as before.
- **Addresses:** e-mail addresses sit in their own bidi-isolated chip and never break a sentence.
- **Small screens:** on screens under 720 dp, auth forms leave the illustration out. With the keyboard open, they also move the main action inline after the fields, so the field being typed in and its error stay visible.
- **Motion** (all still under the OS "reduce motion" setting):
  - welcome bubbles arrive in a stagger, then drift, and scale to fit short screens;
  - buttons and chips have a press scale;
  - sheets spring in over a fading backdrop;
  - the switch thumb springs.
- **Disabled buttons:** sand with stone text (6.1:1) instead of 40% opacity.
- **Chips:** selected chips show a check, so the state doesn't rely on colour alone.
- **Text:** body line height is 24 (1.5).
- **Fixes:**
  - the profile header no longer shows a paper stripe under the status bar;
  - on the hub, the native language name aligns with the other lines in both directions.

## 2. Admin

CSS only (`apps/admin/src/app/[lang]/admin.css`):

- a quieter active navigation item with an inset tangerine bar, mirrored in Arabic;
- card shadow, tabular numerals;
- table header, row hover and focus states;
- hover and disabled states for inputs and buttons;
- tinted notices;
- transitions, turned off under `prefers-reduced-motion`.

Permissions, MFA, masking and metrics are untouched. Playwright selectors are unchanged.

## 3. Design system

Additive tokens in `packages/design-tokens`:

- three tints;
- semantic you/partner/highlight surfaces;
- disabled colours;
- body line height 24;
- a `card` elevation;
- spring presets, press scale, drift and stagger.

Every new colour pair is in the tested `contrastPairs` list (WCAG AA). Springs are tested for a damping ratio of at least 0.6.

New UI primitives: `CodeField`, `Skeleton`, `usePressFeedback`. Refined: Button, Chip, Toggle, Segmented, Sheet, Screen.

## 4. Illustration assets

Six original vector compositions drawn in code (`apps/mobile/src/ui/illustrations.tsx`, react-native-svg, 6.4 KB of source), built from V3's bubble motif:

| Name         | Used on                      | Mirrors in Arabic |
| ------------ | ---------------------------- | ----------------- |
| Conversation | sign-in                      | yes               |
| Mail         | code entry, forgot-password  | yes               |
| Safety       | the empty Blocked list       | yes               |
| Waiting      | the hub's introductions card | yes               |
| Farewell     | account deletion             | yes               |
| Pause        | restricted account           | no                |

They are decorative and hidden from screen readers. No people, flags, logos or baked-in text; no downloads or paid assets.

Two drafts were dropped:

- **Campus:** it repeated V3's sun header on Campus done.
- **Success:** no screen is a plain success moment.

## 5. Audit summary

[design/ui-audit.md](design/ui-audit.md) lists 12 cross-cutting findings and the findings per screen, each with an honest status.

Not done in this milestone (marked ❌ there):

- dialect-name wrapping in language cards;
- chat prompts sliding in during onboarding;
- grouping on the admin overview.

Partly done:

- **Sign-up:** grouping was not changed.
- **Sign-in:** no error summary line was added.
- **Skeletons:** used on the hub only.
- **Haptics:** deferred, because they need a native rebuild.

## 6. Decisions and rationale

[ADR 0008](decisions/0008-visual-refinement.md) and item 16 in [decisions.md](decisions.md). Key choices:

- **Refine, don't replace.** V3's deliberate choices stay: the sun "Student?" button and underlined text links.
- **Additive tokens only.**
- **Motion runs on RN Animated with the native driver.** Reanimated 4.7.1 does not load in this project's Jest setup, so motion built on it would go untested.
- **Illustrations are drawn in code.**

## 7–8. Before/after gallery and EN/AR screenshots

The gallery is outside the repository at `~/heloyu-review/ui-refresh/index.html` (build with `python3 ~/heloyu-review/ui-refresh/build-gallery.py`).

**Before:**

- the Phase 3 screens (commit e989d22): 46 mobile and 23 admin screenshots;
- 3 small-screen screenshots.

**After:** captured by the Maestro screenshot flows on the redesign tree:

- 47 mobile screenshots in EN and AR, including the new hub;
- the small-screen pass;
- admin screenshots;
- design-system showcase shots.

All of them use fictional test-stack accounts only.

## 9. Accessibility results

- **Contrast:**
  - every text pair is ≥ 4.5:1, enforced by token tests;
  - new pairs: ink on the tints 14.9–15.9:1, stone on the tints 6.2–6.6:1, deep teal on the teal tint 6.4:1, disabled text 6.1:1.
- **Screen readers:**
  - illustrations are hidden;
  - the code field stays one labelled text input with error announcements;
  - the hub's settings button is labelled;
  - role, label and state are tested in RNTL.
- **Reduced motion:** every animation holds still when the OS setting is on. Tested for the welcome bubbles, buttons and the switch.
- **RTL:**
  - the whole layout mirrors;
  - directional illustrations flip;
  - codes and addresses stay LTR and isolated;
  - checked on device in every Arabic screenshot flow.
- **Large text and small screens:** a pass at 360×640 dp with 130% font scale.
- **Not done:** a manual TalkBack walkthrough of the new screens. Automated role and label tests cover them.

## 10. Performance

Android production export (`expo export`, Hermes), before = HEAD 9a2674c in a clean worktree:

| Measure              | Before          | After           | Change          |
| -------------------- | --------------- | --------------- | --------------- |
| Hermes bundle        | 5,671,478 bytes | 5,706,392 bytes | +34,914 (+0.6%) |
| Assets               | 2,212,622 bytes | 2,212,622 bytes | none            |
| New npm dependencies | –               | none            | –               |

- Animations use the native driver: transforms and opacity only, nothing on the JS thread per frame.
- **Runtime frame and memory numbers were not measured meaningfully.** The emulator renders with a software GPU (p50 GPU time in seconds), so its `gfxinfo` jank figures describe the emulator, not the app. No before figures were taken.
- **Recommendation:** measure on a physical mid-range Android device before release.

## 11. Test results

**Release gate (fresh, nothing reused), 2026-12-21:** passed on commit 905f348 (tree ad2b534016) in 127 min 15 s.

- `make check`: lint, format, types, coverage gates and admin build; 559 backend tests, 386 mobile tests.
- Admin Playwright: 20/20.
- Maestro on the Android emulator: 10/10 flows.
- Dev data fingerprint unchanged.

**GitHub CI** on 905f348 passed all four jobs: Python, JavaScript, admin end-to-end with the live contract, and Compose.

**Small-screen pass** (360×640 dp, 130% text): the auth screenshot flow passed end to end. That run came before the art fix below, which only removes the illustration on short screens; it was not rerun at small size afterwards. The pass found two problems:

- the illustration pushed a sign-in error under the pinned button (fixed test-first);
- the flows needed longer scroll timeouts on a three-screen settings list.

During development:

- `make check` passed fresh twice:
  - first run: 559 backend, 387 mobile;
  - second run, after the illustration changes: 559 backend, 386 mobile.
- Admin Playwright passed 20/20.
- **Maestro:**
  - the first full run passed 7 of 10 flows;
  - the three failures were one shared cause: the new sign-out subflow asked Maestro to centre a row at the very end of the page;
  - after the fix, all three passed, together with all five screenshot flows.

Dev data was fingerprinted before and after every isolated run, and was unchanged each time.

## 12. Limitations

- **Not done:**
  - dialect-name wrapping;
  - the onboarding chat slide-in;
  - admin overview grouping;
  - the sign-up grouping;
  - the sign-in error summary.
- **Deferred:** haptics, because `expo-haptics` needs a native rebuild.
- **Skeletons** are used on the hub only.
- **Not measured:** runtime performance on real hardware.
- **Not tested:** a manual TalkBack pass of the new screens.
- **Welcome hero on very small screens:** at 360×640 dp with 130% text, the lowest greeting bubble is still partly hidden by the panel (before this milestone, two bubbles were). The bubbles scale down, but their vertical positions don't compress.
- **Arabic numerals** in "Lines filled in" follow the existing locale policy (Western digits).
- **`refined-v3.md` is a proposal.** It does not replace the V3 PDF until approved.

## 13. Design documents

- [design/refined-v3.md](design/refined-v3.md)
- [design/ui-audit.md](design/ui-audit.md)
- [decisions/0008-visual-refinement.md](decisions/0008-visual-refinement.md)
- [design.md](design.md), which now links them

## 14. Git change summary

Commit 905f348, "UI refinement: refined hub, code cells, motion and illustrations (mobile and admin)": 65 files, +2206/−205.

- **Mobile:** UI primitives, the home feature, feature screens, tests, Maestro flows.
- **Packages:** design tokens and localization.
- **Admin:** `admin.css`.
- **Docs:** this report, ADR 0008, `design/`.

This report's results were committed afterwards.

**Secret scan of the staged change:**

- no keys, tokens, private keys or personal data;
- the only credential-like string is the fictional Maestro test password the existing flows already use;
- no environment files, images or build artifacts;
- screenshots stay outside the repository.

## 15. Exploring it

1. `make up`, then `make mobile`.
2. Sign up with any address; the code arrives in the local Mailpit.
3. In the app:
   - the welcome screen shows the bubble motion;
   - verification shows the code cells;
   - onboarding leads to the new hub;
   - the profile screen's settings list ends with the two sign-out rows.
4. Switch to Arabic from the welcome screen.
5. Development builds only: "Development tools" → "Design system" opens the showcase.
6. Run `make admin` for the admin.
7. Open the gallery at `~/heloyu-review/ui-refresh/index.html`.
