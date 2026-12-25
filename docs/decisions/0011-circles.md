# ADR 0011: Circles: who may share one, how seats fill, and what a block does

Decision 1 is superseded by [ADR 0015](0015-exchange-circles.md).

- Status: accepted (Phase 4.5, 2026-12-23)
- Requirements: MAT-03, MAT-15, CIR-02, CIR-04, CIR-05
- Every rule below is **proposed** (brief 4.5) and is a setting or a constant in `engine/rules.py`
- Builds on [ADR 0010](0010-introductions-and-concurrency.md): the same tables, states, lock order,
  expiry and endings

## Context

A circle is three to five people practising the same language together. Everyone in it reads everyone
else's hello and, later, their messages. So one bad pairing harms several people. Seats also free up
over time, and two people can try to take the last one at the same moment.

## Decisions

1. **Every pair fits, at every step.** A circle needs the same exact target language (a dialect is its
   own language here), levels at most two steps apart (an unknown level fits anyone), and every pair
   passing comfort, scope, blocks and exclusions both ways. This is checked when the circle is offered,
   at the final yes, and for each newcomer against every member (`engine/circles.py`). A level gap is a
   new hard filter for circles only (`level`, rules `rules-2026-12-c`).
2. **Three to open, five at most.** The pass builds a group around whoever has waited longest, from
   their best-ranked waiting candidates, and prefers a group that includes a strong speaker (C1 or C2).
   It never requires one. The circle opens when all three say yes, and the room is created in the same
   transaction with a capacity of five.
3. **Counts, never names, while it forms.** Each person sees "2 of 3 said yes". Nobody is named or
   shown, and photos are 404, until the circle opens. Then members see each other as each one's
   visibility choices allow, like partners.
4. **Seats fill one at a time.** An open circle with a free seat gets at most one open invitation.
   The invitation goes to the longest-waiting person who fits every member, and says the circle may grow
   to five. Members aren't asked: each newcomer passes every filter against each of them, and members
   can always leave, report or block.
5. **The last seat goes to one person.** The room row is locked at the final yes and members are
   counted under that lock. A second person accepting the same last seat gets the introduction cancelled
   and keeps their place in line. Tested with two acceptances on separate connections.
6. **"Not now" keeps nobody apart.** A circle isn't a judgement of one person, so a decline or silence
   adds no pair cooldown. The offer ends for all three and they keep their places. Someone who declines a
   seat isn't offered that same circle again during the cooldown (90 days).
7. **A block inside a circle.** The person who blocks leaves that circle at once and goes to the front of
   the line for another (their wait is set to the maximum bonus of 14 days). The app tells them this
   before they confirm. The others see only "Someone left the circle". The blocked person stays. A
   seat invitation between the two is cancelled. Reporting without blocking stays available. As for
   partners, the two are never put together again.
8. **Quiet members keep their seat.** Nobody is removed automatically in Phase 4. A circle below three
   stays open and refills seat by seat, each newcomer consenting by accepting.
9. **No private contact inside a circle.** Members have no way to reach each other one to one. That
   needs a separate mutual introduction.

## Consequences

- Circles reuse partners' guarantees: idempotent answers, expiry by server time, the gentle pause after
  two silences, and the same safety effects of restriction and deletion. A deleted member leaves the
  circle; the circle carries on.
- The pass computes fresh rankings: the cache keys on a person's own inputs and can't know that
  someone new started waiting.
- Not yet measured with real people: the level spread, and whether one invitation at a time fills
  circles fast enough. Both are constants that can change.

Under 4.5c a block leaves every shared circle and gives the blocker priority on a single reused or new request. Other members keep their seats. A new group cannot consist entirely of members of a single existing circle. Membership counts stay private.
