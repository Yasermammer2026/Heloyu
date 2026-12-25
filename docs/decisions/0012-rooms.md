# ADR 0012: Rooms: who can see what, mute, leave, Close and reports

- Status: accepted (Phase 4.6, 2026-12-23); extended for requirements v1.2 (CIR-09, 2026-12-23)
- Requirements: CIR-01 to CIR-05, CIR-09, ACC-10, SAF-02
- Builds on [ADR 0010](0010-introductions-and-concurrency.md) (rooms open in the same transaction as
  the final yes) and [ADR 0011](0011-circles.md) (circle seats and blocks)

## Context

A room is the persistent private space two partners or a circle share once everyone said yes. Phase 4
has no messages: the room must still feel like a place (people, hellos, an opening question) while
being honest that messages come in Phase 5. A room is where people see the most of each other, so
access has to end the moment someone leaves, blocks, is restricted or deleted.

## Decisions

1. **Members only, 404 for everyone else.** Every route under `/v1/rooms/{id}` (the room, mute, Close,
   photos, leave) answers 404 unless the caller is a current member of a room that is still open.
   Former members, people who were blocked out, and anyone guessing an id get the same answer, so a
   404 reveals nothing. A restricted account gets 403 `account_restricted` on every room route, as on
   every other active-account route.
2. **People appear exactly as their own choices allow.** Each member is shown through the profile
   visibility policy with the real relationship (`match`, or `close` where granted), the same way as in
   an introduction. Others are listed only while their account is active: a restricted member or one
   asking for deletion disappears from the room for the others, and their photo is 404.
3. **The real member count, the language and levels.** The count is the members shown. A circle has one
   language; a partner room is an exchange, so each member's own target language and level is listed.
4. **Local time only when both show it.** `share_local_time` is a setting, off by default (a time zone
   narrows down where someone lives). A member's zone is returned only when both the viewer and that
   member turned it on; turning it off hides both directions on the next read.
5. **An opening question, curated, no AI.** Sixteen EN/AR questions written by people live in
   `content/opening-questions.json`. The API image is built from `services/api` only, so it carries a
   copy (`modules/rooms/opening_questions.json`) that a unit test keeps identical. A room's question is
   chosen from its id by a hash: the same for every member, each in their own language.
6. **Mute is private.** It is stored on the member's own row and never appears in what others read. It
   does nothing else yet: Phase 5 will use it to hold back message notifications.
7. **Leave ends access at once.** Leaving a partner room ends the partnership (the same as "End
   partnership": the room closes for both and they are never introduced again). Leaving a circle takes
   only you out; the circle carries on and refills seat by seat, and the last one out closes it.
8. **Close is per person and revocable.** You can grant Close only to someone in a room you're both in,
   never to yourself, and not across a block. Removing it keeps the row with `revoked_at` for the
   record. The relationship provider reads it on every request, so a change shows on the next read.
9. **Reports name the place.** A report may say where it comes from: `profile` (as before),
   `introduction`, `room` or `hello`. A room or introduction must be one both people are or were in,
   otherwise 404. A `hello` report keeps the hello exactly as it read, so a later edit can't hide it;
   staff see it on the case, and only there. The reporter's own export leaves it out (it is the other
   person's words).
10. **Ready for messages.** Phase 5 adds a `messages` table pointing at `rooms.id` and
    `room_members`. Nothing here needs rewriting: membership, `left_at` and `muted_at` already say who
    may read and who wants to hear.

11. **One shared context per room (CIR-09).** Later features (Phase 5 messages, Phase 6 Spark cards)
    need to know what a room's members share, and must not each query profiles to find out. So there is
    one service function, `rooms.service.shared_context` (batched as `rooms.context.shared_contexts`),
    and both room responses carry it additively as `context`:
    - **Contents (an explicit allowlist, extra fields forbidden):** the room id and kind, the room's
      language code, the member ids with each one's target language and level, the interests that
      **every** member the viewer may see chose, and the safe facts. A partner room's facts are the same
      as its introduction's (languages, up to three interests, shared modes and times); a circle's are
      only the same language and up to three shared interests (no modes or times for a group).
    - **Never in it:** answers to the questions, "not sure" states, AI tags, scores, gender, country,
      university, time zone. The queries read only languages, interests, ways of practice and usual
      free times, so nothing else can leak. Withdrawing AI consent changes nothing in it, because no AI
      tag was ever in it.
    - **No learning goal.** The motivation answers are questions about you, which only their owner
      sees, and AI motivations are AI tags. The free-text "reason" line is already shown in the room
      under its own visibility tier. So the context leaves goals out; a later feature that needs one
      must first make a goal that members may see.
    - **Who counts.** A member counts only while the viewer may see them: an active account and no block
      either way with the viewer. A restricted, deleted or blocked member is left out of the members, the
      shared interests and the facts. Interests have no visibility tier of their own: one is revealed only
      when every counted member chose it, which is the existing rule for match facts.
    - **Always fresh.** Computed from PostgreSQL on every read, after `_membership`, and never stored or
      cached, so an edited interest, a member joining or leaving, a block or a restriction shows on the
      next read. The room list loads every room's context with the same number of queries.
12. **Extension points for room activities (described, not built).** No empty tables, flags or
    endpoints exist for features that don't exist yet. When they come:
    - A room activity (a message, a Spark card, a scenario) is a row that points at `rooms.id`. The room
      id is stable across mute, leave and refill, so an activity never needs to move. If it has a human
      author, it also points at `(room_id, user_id)` in `room_members`, so it can say whether its author
      is still a member.
    - A per-room, per-member permission (for example agreeing to Assist mode, or letting a go-deeper
      question read recent messages) is checked in the service right after `_membership`, from a row
      keyed by `(room_id, user_id)` next to `room_members`, and is read on every request like Close.
      Leaving the room ends it with the membership.
    - **Spark is never a member.** Spark has no row in `room_members`, has no person or avatar, and is
      not counted in `member_count`.
    - **Not every entry has a human sender.** Requirements v1.2 §7.2 (clarified 23 December 2026): Spark
      topics and go-deeper questions appear in the shared room as labelled cards every member sees, for
      example "You both like travel and nature. Where would you dream of living?". The Phase 5 message
      design must allow an entry posted by Spark (no sender user id, an explicit `author_kind`) and must
      not assume every entry has a member behind it. Such a card uses only `shared_context`, never raw
      profile data.

13. **A partner room can rest (CIR-10).** `PUT /v1/rooms/{id}/break` starts or requests a joint return from a
    break, behind the same 404 rule; a circle has no breaks (409 `not_a_partnership`). The room stays
    open, mute and Close are untouched, and leave, report and block work as before. `RoomOut` and
    `RoomListItemOut` carry `on_break` (yours) and `partner_on_break`, and each member `on_break`; a
    hidden (restricted) partner's break is not shown either. The room list puts partners first, the ones
    on a break after the others, then circles. A later activity in a room on a break works the same: the
    break is about new introductions, not about the room. The audit records `partnership.break_started`
    and readiness, withdrawal and joint return with no reason.

## Consequences

- One rule (`_membership`) guards every room route; the tests walk every route for outsiders, former,
  blocked, restricted and deleted members.
- A circle member who is restricted still holds their seat (no automatic removal, ADR 0011 rule 8)
  but is invisible until the restriction ends. If it ends, they reappear as before.
- The shared context is read through `_membership` like everything else in a room, so the same tests for
  outsiders, former, blocked, restricted and deleted members cover it. Its own tests are in
  `tests/integration/test_room_context.py`.
