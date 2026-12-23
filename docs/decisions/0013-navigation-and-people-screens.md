# ADR 0013: Navigation and the People screens

- Status: accepted (Phase 4.7, 2026-12-23)
- Requirements: brief 5.1–5.3 and 5.7; Design V3 pp. 10–16 and 19
- Replaces the "No tab bar" line of [ADR 0008](0008-visual-refinement.md) (decision 7), which held while the
  app had one signed-in screen. Builds on [ADR 0010](0010-introductions-and-concurrency.md),
  [ADR 0011](0011-circles.md) and [ADR 0012](0012-rooms.md).

## Context

Phase 4 gives Heloyu places to be: the people you were introduced to, your rooms, and what is coming next.
V3 shows a floating ink bar with People, a raised Talk bubble and Explore (pp. 10–15). The brief asks that
the bar appear only where there are places to move between, that nothing on the screens pretend to be a
feature that isn't built, and that every screen can be reviewed in each of its states with fictional people.

## Decisions

1. **Three places under one floating bar.** `src/app/(app)/(places)/` holds People (`/home`), Talk and
   Explore. Its layout renders the screen and the `FloatingNavBar` from `@/ui`; moving between places
   replaces the screen (the places are siblings, not a history). Expo Router's tab navigator isn't used:
   the bar is our own component (spring marker, RTL mirrored, reduced-motion aware), and a plain layout
   keeps it out of every other screen.
2. **The bar is hidden where you are doing one thing.** Questions, How we match you, Finding, an
   introduction, It's a yes, a room and Your hello are stack screens outside the group, so they have the
   whole screen and a back button. Onboarding, the profile and the safety screens are unchanged.
3. **One hero on People.** The home shows "Hi Lina" and one large card for the most important thing now,
   in a fixed order: an introduction waiting for you, else your partner, else your circle, else the
   questions if they aren't answered, else looking, else paused, else "introductions are resting" (switched
   off for everyone), else "Meet someone". Everything else is a quiet row below.
4. **Only what is true.** No unread counts or Talk badge, no "Talk now", no "3 free now", no message
   composer, no times we don't know. Finding has one status line that is always true ("Nobody fits yet"
   only when the server says so) and at most two suggestions. A room says "Messages come next".
   Explore is one honest page.
5. **Choosing a format where you start.** Finding offers both formats. Starting one you hadn't chosen adds
   it to your preferences first (everything else saved as it was, frequency left alone), because the
   server only starts formats you chose.
6. **Safety wherever people are.** The introduction's shield opens the person sheet; a room's shield opens
   "Your call" (Mute, Leave, Report, Block, each saying what it does). Reports carry where they happened
   (`context` with the introduction or room), so staff see the place.
7. **A state gallery for review, never shipped.** `src/dev/people-states.tsx` renders every Phase 4 screen
   in each state (and long names, test people, Arabic) over a query client seeded with fictional data.
   React Query is set offline while a state is open, so the screens' polling and buttons never reach the
   development API, and no real account can appear in a screenshot. `src/dev` is empty in production
   bundles and the routes redirect home outside development.
8. **Arabic is written for anyone.** Labels avoid gendered imperatives (verbal nouns such as «البحث عن
   شريك», or first person «أقول مرحبًا»), names are isolated, and every count uses the six Arabic plural
   forms; the localization tests require all six wherever English has a plural.

## Consequences

- The Maestro flows wait for the People home's "Your hello" row (present in every hero state) instead of
  the Phase 3 "Introductions open soon" card, and open the profile from the avatar.
- End-to-end runs need the matching pass: the test stack gains a worker and beat under the Compose `e2e`
  profile, started only by the end-to-end targets.
- Adding a fourth place means changing the bar and this group together.
