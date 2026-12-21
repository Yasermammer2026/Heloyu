# ADR 0006: Safety controls and the data lifecycle

- Status: accepted (Phase 3.7, 2026-12-20)
- Requirements: SAF-01–04, SAF-07, SAF-08, DATA-03, ARC-08 (preferences only)
- Design: V3 p. 19 (block/report sheet pattern), p. 27 (Blocked, Download my data, Delete account)
- Retention periods: development proposals, configurable, **pending legal review** before production

## Context

Phase 3 has no matching, rooms or messages, so there is nobody to block or report yet, and a people
directory just to show these controls is explicitly ruled out. The controls still have to exist, be
enforced server-side and be ready for Phase 4. Moderation needs human review, an appeal channel and an
audit trail. People need to see and withdraw optional consents, get a copy of their data and delete their
account, while safety records survive in pseudonymous form.

## Decisions

1. **Blocks are rows plus one policy.** `blocks(blocker, blocked)`; `policies.is_blocked(a, b)` is two-way
   and every later feature must call it (matching, rooms, messages, notifications, profile reads; the
   visibility policy already hides everything when blocked). Only the blocker can lift it; the other
   person is never told. Idempotent; rate limited; audited.
2. **Reports join one active case per person.** A report (11 community-rule categories, optional details
   ≤ 1000 characters, optional "also block") opens a case for the reported person or joins the case
   under review, raising its severity to the highest category (threats and under-age are urgent). Case
   history names the report, never the reporter, and the reporter sees only received/reviewing/closed.
   Evidence beyond the person's own words arrives with the content it would come from (Phase 4).
3. **Cases follow a small state machine decided by people**: open → in review → actioned or dismissed →
   closed; a closed case can be reopened when no other case is active. Each move is a case event and an
   audit event. Staff screens are 3.8.
4. **A restriction suspends, but leaves a way back.** Restricting stores the previous status and makes
   every product route answer 403 `account_restricted` from the next request (status is read per
   request). The person can still sign in, read the restriction and its plain-words message, appeal
   once, and contact support (`RestrictableAccount` routes only). Overturning the appeal or the end date
   (lifted by the hourly sweep, or when the app next asks) restores the previous status.
5. **Consents**: the full history is visible. Optional processing (Spark AI assistance, waiting-list
   contact) can be withdrawn at once, server-side; Terms, Privacy, Community rules and the adult
   attestation can't be withdrawn on their own: leaving them means deleting the account.
6. **Export**: one request at a time (repeating it returns the current one), built right after the
   response from a single inventory of where personal data lives, stored privately as a zip
   (`heloyu-data.json` plus the photo) and available for 24 hours (the approved export-link period).
   Within that time the app asks for a one-time link valid 15 minutes, created only for the signed-in
   owner and stored as a hash, as often as needed; it opens in a browser, so the
   app needs no file-system access. Others' data (who reported or blocked them) and internal secrets are
   never included.
7. **Deletion**: a confirmed request ends every session at once (GoTrue global sign-out plus the access
   token denylist) and schedules removal after 14 days. Signing in during that time shows the date and
   offers to cancel. Completion (hourly sweep): the auth account is deleted first (an outage postpones
   it), then every row in the inventory marked "delete", the photo and exports; the account becomes a
   tombstone (id, status, dates) so safety records stay linked to an id that identifies no one, with the
   person's own words removed from them, until those records reach their own retention end.
8. **One inventory** (`modules/privacy/inventory.py`) lists every table that points at a person, with
   what export and deletion do; a unit test fails if a new table is missing from it.
9. **Retention sweep** (Celery Beat, hourly; all periods are settings): exports after 24 hours; deletions
   after 14 days; restrictions at their end date; closed cases (with their reports and history) and
   lifted restrictions (with their appeals) 12 months after closing; audit events after 12 months.
10. **No directory to demonstrate blocking**: development and test builds can create two fictional people
    (`POST /v1/dev/fictional-people`), marked `is_fictional`, with no auth account. The router is not
    mounted in production and each request checks the environment again; both are tested.

## Consequences

- Phase 4 must call `is_blocked` everywhere people could meet, and add evidence references to reports.
- Staff (3.8) decide cases and appeals through the service functions here; the RBAC matrix gives them to
  moderators.
- Production needs the Celery worker and beat running for exports to expire and deletions to complete.
- Nothing here claims legal compliance; the periods and texts need qualified review.
