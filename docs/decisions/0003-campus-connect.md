# ADR 0003: Campus Connect — university e-mail codes, keyed hashes and invites

- Status: accepted (Phase 3.5, 2026-12-20)
- Requirements: ACC-06 (Campus part), ACC-07, LAN-05, SAF-05, ADM-02 (university part, data only)

## Context

Campus is one of four scopes (V3 p. 6). It must need "appropriate university affiliation" (ACC-06), offered as an
optional verification with an institutional e-mail and one-time code, invite attribution and a skip path (ACC-07, V3
p. 8). Verification must never be presented as identity, trustworthiness or safety (SAF-05). Invites must attribute
without exposing who joined (LAN-05). The verified institutional country must stay separate from the self-declared
home country (approval condition, 2026-12-18).

## Options compared

| Option                                             | For                                                                              | Against                                                                                        |
| -------------------------------------------------- | -------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| GoTrue e-mail OTP for a second address             | reuses the provider                                                              | GoTrue ties OTPs to the account's own e-mail; a second, unverifiable identity would be created |
| Magic link to the university address               | one tap                                                                          | e-mail apps rarely open `heloyu://`; no HTTPS App Links domain yet (same reason as ADR 0001)   |
| **Heloyu-sent six-digit code, hashed in Redis**    | works on any mail client, short-lived, no new identity, same UX as account codes | Heloyu owns rate limits and attempt counting                                                   |
| SSO with each university (SAML/OIDC, e.g. eduGAIN) | strongest signal                                                                 | per-institution agreements; out of scope for Phase 3                                           |

## Decision

1. **Six-digit code** from `secrets.randbelow`, e-mailed by Heloyu (Mailpit in development and test). Stored in Redis
   only as an HMAC-SHA-256 bound to the account (`code:<user id>`), with the university and the address hash:
   - valid 10 minutes (`CAMPUS_CODE_TTL_SECONDS`); five wrong tries end it; a new request replaces it;
   - compared in constant time; a code works only for the account that asked for it.
2. **The institutional address is never stored.** The membership keeps `email_hash` = HMAC-SHA-256 with a server secret
   (`CAMPUS_HASH_KEY`, required and ≥ 32 characters in production). A plain SHA-256 of an address could be reversed by
   guessing; a keyed hash cannot without the key. Partial unique indexes keep **one active membership per person** and
   **one active account per university address**.
3. **Domain matching**: an address matches the university that issues its domain or any parent domain
   (`mail.kestrel.example` → `kestrel.example`), most specific first, never a bare top-level domain. IDNA domains are
   compared in ASCII form. Universities are operational data managed by staff (3.8); none are seeded in production.
4. **Memberships** record `verified_at` and `expires_at` (365 days, `CAMPUS_MEMBERSHIP_DAYS`, a proposal) and end by
   leaving, replacement (verifying again) or staff action. `campus_scope_allowed` needs a current membership at a
   university still `active`. Ending a membership **does not change the saved scope**: it stays Campus, refused on save
   and treated as unavailable, so nothing is broadened silently (ACC-06). The person chooses again.
5. **Countries**: `universities.country` is the institution's verified country; `profiles.home_country` stays the
   person's own choice. They are never merged or inferred from each other.
6. **Invites** are `heloyu://invite/<slug>` links (random 12-character slugs, optional expiry, revocable). Before sign-in
   the app remembers the slug in the keystore; after sign-in and the age check it records the **first** invite once
   (`invite_attributions`). Public invite lookups return only the university and whether the link works. Staff will see
   counts per invite, never people. An invite never skips eligibility, consent or onboarding.
7. **Wording** (EN/AR): the e-mail and screens say the address is used only to send a code and is not kept; the done
   screen says Campus "shows where you study, nothing more" — no identity, trust or safety claims (SAF-05).
8. **Limits**: lookups 30 per minute per client address; codes 5 per hour per account and per university address;
   verification 20 per hour per account; invite writes 20 per hour per account. Audit events: `campus.verified`,
   `campus.left`, `university.created`, `university.invite_created` (ids only, never addresses).

## Consequences

- A person who loses access to their university mail keeps their account; only Campus stops when the membership expires.
- Staff screens for universities, domains, invites and membership revocation arrive in 3.8; until then the CLI
  (`python -m heloyu.cli add-university`, `add-invite`) adds them, with audit events.
- University SSO can be added later as another way to create the same membership record.

## University students (4.5d)

Campus requires the same active university. University students allows any two current memberships at active universities. Check both choices for every pair, including seats and final acceptance. A university address proves access to that mailbox only. Loss of membership leaves saved preferences and existing rooms intact. Migration 0022 narrows both student scopes to Campus during rollback.
