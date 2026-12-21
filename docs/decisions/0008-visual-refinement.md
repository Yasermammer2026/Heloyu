# ADR 0008: Visual refinement of the Phase 3 screens

- Status: proposed for approval (UI/UX milestone, 2026-12-21)
- Scope: every implemented mobile screen and the admin app. Not a new feature and not a new design: a refinement of Design V3, which stays the official reference and is not modified.
- Detail: [design/refined-v3.md](../design/refined-v3.md) (the proposed refined revision) and [design/ui-audit.md](../design/ui-audit.md) (per-screen audit)

## Context

Phase 3 delivered every flow faithful to V3. Seen on a device, the screens read as assembled rather than designed:

- screens V3 doesn't draw (code entry, home, deletion) were plain stacks;
- disabled buttons faded to a near-illegible grey;
- a signed-in placeholder carried two sign-out buttons;
- small phones lost fields behind the keyboard;
- nothing moved except a loading indicator.

## Decisions

1. **Refine, don't replace.** The six brand colours, Figtree with IBM Plex Sans Arabic, the speech-bubble shapes, the visibility pills, the settings tiles and the four states stay as V3 draws them. Where V3 draws something deliberately (the sun "Student?" button, underlined text links), it stays.
2. **Additive tokens only.**
   - Three quiet tints (`tangerineTint`, `tealTint`, `sunTint`) for icon marks and hub cards.
   - Disabled colours (sand with stone text, 6.1:1, instead of 40% opacity).
   - Body line height raised from 22 to 24 (1.5).
   - A soft `card` elevation, spring presets, a press scale, a drift and a stagger.

   Every new colour pair is in the tested contrast list.

3. **Motion on React Native's Animated API with the native driver.**
   - Reanimated 4.7.1 is installed but does not load under this project's Jest setup (`setCSSEventHandler is not available in JSReanimated`, even with its official mocks), so it would leave motion untested.
   - Transform and opacity animations with `useNativeDriver: true` run on the UI thread, which is what the motion here needs.
   - Every animation checks the live OS "reduce motion" setting and then holds still.
4. **Illustrations drawn in code.**
   - Six original vector compositions in `react-native-svg` (already a dependency), built from the bubble motif and the palette.
   - No downloads, no AI imagery, no people likenesses, no text baked in.
   - Decorative and hidden from screen readers; directional ones mirror in Arabic.
   - About 9 KB of source, no image assets.
5. **The signed-in home becomes a hub of existing data.**
   - It shows the greeting, the language being practised and level, Campus status, profile lines filled in, and an honest "Introductions open soon" (no promise of a notification).
   - Sign-out and sign-out on all devices moved to the settings list on the profile screen, with the same actions and test ids.
   - No tab bar: navigation stays as built (approved 2026-12-21).
6. **Small screens.**
   - On windows under 720 dp with the keyboard open, the auth frame moves its main action inline after the fields.
   - The welcome bubbles scale to fit.
7. **No haptics in this milestone.** `expo-haptics` is a native module: adding it means rebuilding the development client on every machine. It's left for a build that ships native changes anyway.
8. **Admin: CSS only.** A quiet current-page marker, soft cards, tabular numbers, row hover/focus, tinted notices and hover states (off under reduced motion). No markup, permission, query or copy changes.

## Consequences

- The four Maestro flows that signed out from the home screen now go through a `sign-out` subflow (profile → scroll → tap); every flow waits for the hub's "Introductions open soon" instead of "You're in."
- `Screen` no longer reserves space for the offline banner while online (a regression test covers the stripe this caused).
- V3 remains the reference. `design/refined-v3.md` is a proposal for a V3 revision, for the product owner to accept, change or reject.
