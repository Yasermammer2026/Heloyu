# ADR 0004: Profile visibility tiers, the owner's preview and settings

- Status: accepted (Phase 3.6, 2026-12-20)
- Requirements: ACC-10, ACC-11 (stored preference), ACC-12, SAF-06, ARC-06, DATA-01, DATA-04 (part)

## Context

V3 p. 27 says "Tap the eye to choose who sees each line" with three tiers: Matches, Close and Hidden. The
requirements ask for user-controlled disclosure (ACC-10), server-side enforcement (ARC-06) and data minimisation
(DATA-01). Phase 3 has no relationships yet (introductions, partnerships, circles and "close" grants all arrive in
Phase 4), so nobody but the owner can be shown a line today. We still need the rules in place, tested, and visible to
the owner.

## Options compared

| Option                                           | For                                            | Against                                                                     |
| ------------------------------------------------ | ---------------------------------------------- | --------------------------------------------------------------------------- |
| Filter in each client                            | simple                                         | not enforcement: any client bug or modified app leaks lines (fails ARC-06)  |
| Visibility columns on `profiles` (one per line)  | one row read                                   | a migration per new line; tiers mixed with content                          |
| **`profile_field_visibility` rows + one policy** | new lines need no migration; one tested policy | a second table; a missing row must mean "default"                           |
| Row-level security in Postgres                   | enforced by the database                       | the rule depends on relationships the database cannot see yet; harder tests |

## Decision

1. **One pure policy**, `profiles/visibility.py`: `visible_lines(values, tiers, relationship, blocked=…)`.
   - Hidden: only the owner.
   - Matches: the owner, and people in an introduction, partnership or circle with them (Phase 4).
   - Close: the owner, and people the owner explicitly let closer, per person and revocable (Phase 4).
   - A block hides everything both ways. Empty lines are never shown.
   - Gender is never a profile line: it exists only for the "Comfortable with" preference (decision of 2026-12-18).
2. **Defaults** (a missing row): Home, Why and Three words = Matches; Work = Close; Age = Hidden; University = Matches.
   V3's demo shows Three words as Close; the approved plan's default (Matches) is kept and documented as a deviation.
3. **Relationships come from a provider.** `NoRelationshipsYet` answers "self" for the owner and "none" for everyone
   else, so no other person can read any line in Phase 3 ("Invisible until you're matched", V3 p. 7). Phase 4 swaps in
   the real provider without changing the policy or its tests.
4. **The owner's preview** (`GET /v1/me/profile/preview?as=match|close`) runs the same policy as a match or as someone
   close would get, so what the owner sees is exactly what would be served. There is no endpoint that returns another
   person's profile in Phase 3.
5. **Settings** live in `user_settings` (pause matching, quiet hours 22:00–08:00 by default, larger text, five
   notification choices with reading nudges off). Notification choices are stored only: Phase 3 sends no push
   messages. Spark is not a setting but the revocable AI-assist consent (ACC-09), granted or revoked with an audit
   event; it is never a condition of using Heloyu. Frequency, scope and home country stay in `preferences` and
   `profiles` and follow the same rules as onboarding (Campus needs a membership; Country needs a home country).
6. **Larger text** scales Heloyu's type by 1.15 on top of the system font size, which always applies.

## Consequences

- Every new profile line needs a field name, a default tier and a test row in the policy matrix; no migration.
- Staff tools (3.8) never read lines through this policy: they see account status only, never DOB, gender or Hidden
  lines.
- Tests: the policy matrix (every tier against every relationship, blocks, empties, gender) in unit tests; the
  previews, defaults, per-person isolation and permissions in integration tests.
