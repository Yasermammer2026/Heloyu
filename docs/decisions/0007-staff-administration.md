# ADR 0007: Staff accounts, mandatory TOTP and role-based administration

- Status: accepted (Phase 3.8, 2026-12-20)
- Requirements: ADM-01, ADM-02, ADM-03 (Phase 3 scope), LAN-03 (waiting-list notice), SAF-10
- Approved by the product owner on 2026-12-19: the role matrix below and mandatory TOTP for every staff account
- Design: the admin app follows the V3 tokens (colours, type, radii, spacing); V3 has no admin screens

## Context

Phase 3 needs people to run Heloyu: moderators review reports and decide appeals, support staff answer
requests, operations staff open languages and manage universities, and administrators manage staff and read
the audit log. Staff hold powerful permissions over other people's accounts, so a stolen password must not
be enough, each role must see only what it needs, and no staff screen may show what app users keep private.

## Decisions

1. **Same identity service, separate population.** Staff sign in through the same self-hosted GoTrue as app
   users (ADR 0001), but a `staff_members` row (role, active, who created it) makes an identity staff. A staff
   identity can't use the app (`invalid_credentials` from app sign-in) and an app account can't become staff:
   creating staff with an address that has an app account is refused (`email_in_use`). Staff addresses
   should be work addresses.
2. **TOTP is mandatory and verified on every sign-in.** Password sign-in yields only a first-factor
   (`aal1`) session that can do nothing but enrol or verify TOTP. Every `/admin/v1` route except the sign-in
   steps needs `aal2`. Codes can't be replayed (Redis, per member and code, 2 minutes). No SMS, no e-mail
   codes, no "remember this device". A lost authenticator is reset by another administrator, never by the
   member (audited).
3. **No password is ever chosen by someone else.** Creating staff (admin screen or, for the first
   administrator, `python -m heloyu.cli create-staff`) sets a random password nobody learns and e-mails a
   6-digit code; the member chooses their own password with it (the same path as "forgot password").
   Setting a password signs out every session of that member.
4. **Roles and permissions** (approved matrix; checked by the API on every route, the admin UI only hides
   what would be refused):

   | Permission                                                 | support | moderator | operations | administrator |
   | ---------------------------------------------------------- | ------- | --------- | ---------- | ------------- |
   | overview: health, aggregate counts                         | ✓       | ✓         | ✓          | ✓             |
   | accounts: exact lookup, status, contact e-mail             | ✓       | ✓         | –          | ✓             |
   | support requests                                           | ✓       | –         | –          | ✓             |
   | safety: reports, cases, restrictions, appeals              | –       | ✓         | –          | ✓             |
   | catalogue: languages, waiting lists, universities, invites | –       | –         | ✓          | ✓             |
   | staff management                                           | –       | –         | –          | ✓             |
   | audit log                                                  | –       | –         | –          | ✓             |
   | switches: pause matching or AI help (Phase 4, proposed)    | –       | –         | ✓          | ✓             |

   Phase 4 added the last row (brief: "audited pause switches", "the role matrix extended"). It is a proposal
   awaiting the product owner: operations already own the catalogue, which opens and closes matching per
   language. Every change is audited as `switch.changed` with the old and new state and the reason. The
   matching overview needs only `overview`: it holds aggregates, with groups of 1 to 4 people hidden.

   Nobody changes their own role or status or resets their own TOTP. Appeals are decided by someone other
   than the moderator who restricted the account.

5. **What staff never see.** No admin response contains date of birth, age, gender, Hidden profile fields,
   profile photos, free-text profile answers or who reported someone. Account lookup is exact (an id or a
   whole e-mail address): there is no list or search of people. Tests assert the absence of these keys in
   every admin response.
6. **The admin app keeps tokens on its server.** It is a Next.js app; sign-in, TOTP and every change are
   server actions. Access and refresh tokens live in `httpOnly`, `SameSite=Strict` cookies (`Secure` except
   on plain-HTTP loopback for local development and tests); the browser's JavaScript never sees them. The
   proxy renews the access token shortly before it expires; a refused refresh removes the cookies. The
   short-lived first-factor session for the TOTP step lives in its own cookie for 10 minutes at most.
7. **Everything a staff member does is audited**: sign-in steps, password set, staff created/updated, TOTP
   reset, case moves, restrictions and lifts, appeal decisions, support updates, language status changes and
   waiting-list notices, university and invite changes. The audit log is read-only and administrator-only.
8. **Opening a language tells its waiting list once.** Changing a language to open sends one e-mail (in the
   person's app language) to each waiting-list entry whose waiting-list contact consent is still active,
   whose account is active or onboarding, and who hasn't been told; `notified_at` makes it once only.

## Consequences

- A compromised staff password alone gives no access; a compromised authenticator needs the password too.
- Losing the only administrator's authenticator needs the CLI (server access) to create another
  administrator: intentionally, there is no web recovery for that case.
- Staff can't browse people, which slows some support work: deliberate, to protect users' privacy.
- Rate limits: sign-in 5 per account and 30 per address per 15 minutes; TOTP 5 per member per 15 minutes;
  password codes 5 per staff address and 30 per client address per hour (all admin traffic comes from the
  admin server, so the client-address limits are shared by the whole team).

## Alternatives considered

- **A separate identity provider for staff** (e.g. a second GoTrue or an SSO): stronger separation, but more
  to run and nothing it protects that decisions 1–2 don't; revisit with a company SSO in production.
- **WebAuthn/passkeys** instead of TOTP: stronger against phishing; GoTrue's WebAuthn support is newer and
  the admin needs a working second factor now. Recommended for Phase 4+ as an addition.
- **Tokens in browser storage**: simpler, but readable by any script that runs on the page; rejected.
