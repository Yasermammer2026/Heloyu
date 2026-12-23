# ADR 0012: Rooms: who can see what, mute, leave, Close and reports

- Status: accepted (Phase 4.6, 2026-12-23)
- Requirements: CIR-01 to CIR-05, ACC-10, SAF-02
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

## Consequences

- One rule (`_membership`) guards every room route; the tests walk every route for outsiders, former,
  blocked, restricted and deleted members.
- A circle member who is restricted still holds their seat (no automatic removal, ADR 0011 rule 8)
  but is invisible until the restriction ends. If it ends, they reappear as before.
