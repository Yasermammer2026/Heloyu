# ADR 0010: Partner introductions, one state machine, and how races are prevented

- Status: accepted (Phase 4.4, 2026-12-23)
- Requirements: MAT-01, MAT-02, MAT-07 to MAT-10, MAT-14; requirements §3.2 (introduction states)
- Brief defaults applied, all **proposed** and all settings: introductions last 48 h; configurable active partners
  and the configured number of circles per person; one open introduction per format; a 90-day cooldown after "Not now" or an
  expiry; never again after a block or an ended partnership; a gentle pause after 2 expiries in a row
- Open before production: whether the 48 h and 90 days suit real people (watch the aggregates); legal
  review of the e-mail's wording

## Context

Two people must each say yes before a room opens, without either learning who said it first, and a
"Not now" must never say who or why. Several things act on the same rows at once: both people, their
other devices, the matching worker, the expiry sweep, blocks, staff restrictions and deletions. A race
must never leave two open introductions for one person, two rooms for one introduction, or a room for
two people who no longer fit.

## Decisions

1. **One introduction model for every format.** `introductions` holds the offer (format, language,
   rules version, `expires_at`; the shared facts are computed when read, see 14). `introduction_participants` holds each person's own
   answer. A circle (4.5) is the same model with three to five participants. `match_requests` holds who
   asked, per format, with `waiting_since` kept through "Not now" and expiry, so being requeued never
   costs anyone their place.
2. **One state machine.** `offered → accepted | declined | expired | cancelled`, nothing else and
   nothing after a closed state (`service.TRANSITIONS`, `_move`). A check constraint ties
   `closed_at` to the state.
3. **The database refuses what a race could break.** These are partial unique indexes:
   - one open request per person and format;
   - one open introduction per person and format (`introduction_participants.open`, denormalised with
     the format for exactly this);
   - one room per introduction.

   A pair exclusion is stored once, lowest id first (check constraint). "Never" is `until IS NULL` and is
   only allowed for blocks and endings (check constraint).

4. **One lock order everywhere.** The introduction row first, then the match requests ordered by user
   id, then people (a transaction advisory lock per person, in key order, `partners.lock_people`; see
   15), then rooms. Every multi-row write follows it, so two writers can wait for each other but never
   deadlock. The expiry sweep uses `SKIP LOCKED`, so it never waits behind a person answering.
5. **PostgreSQL decides, at every step.** An offer rechecks every hard filter from the database (never
   the cache) under the request locks. The final yes rechecks again, with the introduction itself left
   out of the capacity count, and opens the room and its members in the same transaction. If anything no
   longer fits (a changed preference, a new block, an expired campus), it is cancelled and both people go
   back to waiting.
6. **Idempotent actions.** Asking twice, pausing twice, stopping twice, ending nothing, and giving the
   same answer again change nothing. A different answer after the introduction closed is a 409. Two
   devices asking at once leave one request: the insert sits in a savepoint and the loser reads the
   winner's row.
7. **Expiry by server time.** Reading `/v1/me/matching`, reading an introduction or answering one
   expires it first if its time is up. The minute-by-minute sweep is only a backstop. Someone answering
   too late is refused (409 `introduction_expired`) and the expiry stands, but their answer still counts
   as an answer for the gentle pause.
8. **What each ending does:**
   - "Not now": both requeued with their place; 90-day cooldown for the pair.
   - Expiry: the same cooldown; each person who said nothing counts one expiry, and two in a row pause
     their request with reason `expired_twice` until they resume. Anyone who answered resets to zero.
   - Stopping: the open introduction is cancelled and the other person keeps waiting. No cooldown,
     because stopping judges nobody.
   - Ending a partnership: the room closes, both become idle, and the pair is never introduced again.
     Either may ask for someone new.
9. **Safety effects in the same transaction** (brief §2.4).
   - A block cancels open introductions between the two, closes a shared partner room, revokes Close
     access both ways, and records "never". Unblocking restores none of it.
   - A restriction and a deletion request cancel the person's open introductions; the others keep
     their place. Completing a deletion closes their partner room and takes them out of circles.
10. **Visibility comes from real relationships** (brief §2.3). `Relationships` reads open introductions,
    shared active rooms and Close grants, and a block overrides everything. A person with no current
    relationship is not shown at all, even inside an old introduction. Photos are served only through
    `/v1/introductions/{id}/people/{user}/photo`, only while the owner's photo tier allows it, with
    `private, no-store`. Every other case is a 404.
11. **The matching pass searches only people who are waiting.** A pool is applied in SQL before the
    candidate limit, so a large population can never hide someone who asked to be introduced. Whoever has
    waited longest goes first, and each offer commits on its own.
12. **The e-mail is content-free** (brief §2.11): "Someone would like to say hello", in the person's app
    language, with no name, photo, language or university. `notify_after` is set at the offer: after
    quiet hours, in the person's zone, or never if new-introduction e-mails are off. A notice is claimed
    (committed) before it is sent, so it goes at most once. Nothing goes for an introduction that ended
    or was answered, or to test people.
13. **Switches.** `MATCHING_ENABLED` (on in development and test, off in production unless set) and the
    staff pause switch `matching` stop asking and offering. Stopping and answering keep working, so nobody
    is stuck. Writes are rate limited (60 an hour per person).

14. **Facts are computed when read, not stored (CIR-09, requirements v1.2, 23 December 2026).** Until then
    `introductions.facts` kept a snapshot taken when the offer was made, and every participant got it back
    for ever: after a block, a "Not now", an expiry or an ended partnership (when `people` was already
    empty), and after someone removed a shared interest. CIR-09 says a stored reason is not permanent
    authorisation. `introduction_out` now:
    - returns facts only while the viewer may still see the others: an offered introduction the viewer is
      still open in (and, for partners, the other person is still visible to them and has an active account, as in the room), or an accepted one
      whose room is open with the viewer still in it;
    - recomputes them from current data with the same `shared_facts` that matching uses, so a fact that is
      no longer shared disappears on the next read, for both people. A circle introduction says only
      "same language", as before.

    The other people in an introduction are shown, and their photos served, only while their account is
    active, the same rule as in rooms (ADR 0012 rule 2): a restricted partner disappears from the
    introduction too, with no facts.

    The snapshot is therefore unnecessary and is dropped (migration 0014): keeping a copy of shared
    interests that nothing reads would be data kept without a purpose. The downgrade re-adds the column
    with an empty list in each row; the old snapshots are not recoverable, by design.

15. **Partner break (CIR-10, requirements v1.2, 23 December 2026).** Approved by the owner: either person
    may take another partner during a break (also the one who started it), it can repeat, and the partner
    sees the break. Everything else below is proposed and kept easy to change.
    - **What counts.** A partnership is _on a break_ while either of its two people is on one, otherwise
      _active_. A new partner introduction needs fewer active partnerships than `PARTNER_LIMIT` and
      fewer partnerships in total than `PARTNER_CAP`. The total counts active ones, ones on a break
      and an open partner introduction. Both are server settings. The offer checks
      both; the final yes checks only the cap, with its own introduction left out of the count, so an
      introduction still open when a break ends may become a partnership and nobody is let down.
    - **Counted from rows, guarded by locks.** `partners.counts` reads the real memberships every time. The
      offer and the final yes take each person's lock after the match requests and count again, so two
      offers or a final yes and a break change at once can't pass the cap. The person lock is a
      transaction advisory lock keyed by the id, not the `users` row: completing a deletion locks that row
      before it ends introductions (the opposite order), and ordinary profile writes update it.
    - **MAT-10, 25 December 2026.** Migration 0020 retains unique active circle membership.
      Server settings alone control partner capacity. Set PARTNER_LIMIT and PARTNER_CAP in the
      API and worker environment and restart both. The cap must be at least the active limit.
      Existing rooms survive a decrease. Each new introduction requires a request and two yeses.
      Seekers without partners come first, including before the candidate cut. Breaks count for this
      priority. A Redis cursor advances through the queue in bounded passes and wraps at the end.
    - **Ending a break always works.** Everyone keeps every partnership. Someone who is then at the limit
      (or the cap) has their waiting or paused partner request closed, so the app never shows a search
      that cannot succeed. An open introduction is not touched.
    - **Endings with several partners.** `end_partnership` takes the room. `POST /v1/me/partnership/end`
      keeps working for installed apps with one partnership, takes an optional `room_id`, and with more
      than one and no room refuses with 409 `several_partnerships`. It never guesses. Leaving a room ends
      exactly that partnership. Ending or blocking clears the break.
    - **Not the other pauses.** A break is not `matching_paused` and not the pause on a request; changing
      one never changes another. Nothing starts by itself: each person must ask to be introduced.
    - **Privacy.** A partner sees the break and nothing else: no response tells one partner about the
      other's other partnerships, and no text says the other may meet, or has met, someone new.

## Consequences

- Races were tested on separate PostgreSQL connections: two final yeses, yes against "Not now", one
  person offered two partners at once, three devices asking at once. Each ends with exactly one outcome.
- The first yes is not observable: the other person's view of the introduction and of
  `/v1/me/matching` is identical before and after it.
- A circle (4.5) needs only new pairing logic and the "fills seat by seat" rule. The tables, locks,
  states and endings above already hold for three to five people.

Migration 0021 retires the single-circle index. For a new group, free seat or final acceptance, lock requests, then people in identifier order, then the existing room if any. Count active memberships under those locks and reserve one place for an open invitation. The final acceptance excludes its own reservation. Rolling back retains the oldest seat and records departures from additional seats without deleting history.
