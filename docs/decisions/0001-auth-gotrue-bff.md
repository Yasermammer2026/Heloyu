# ADR 0001: Authentication with self-hosted Supabase Auth (GoTrue) behind the Heloyu API

- Status: accepted (Phase 3.2, 2026-12-19)
- Requirements: ACC-01, ACC-02, ARC-07, SAF-04, SAF-10
- Supersedes: none. Builds on the Phase 3 decision (user, 2026-12-18) to self-host Supabase Auth.

## Context

Heloyu needs email and password accounts, Google and Apple sign-in, verified email, password recovery, refresh-token rotation, immediate revocation, and TOTP MFA for staff. It must never implement password cryptography itself. The mobile and admin apps must never hold provider credentials. Eligibility (18+, terms, privacy) must be enforced on the server before an account becomes active.

## Decision

1. **GoTrue `supabase/gotrue:v2.200.0`** (released 2026-12-16; it patches Go 1.27.5, x/net and go-jose and fixes an MFA last-factor lockout). It runs in its own database `heloyu_auth` (schema `auth`, role `supabase_auth_admin`), separate from the Heloyu domain database.
2. **Backend-for-frontend.** The mobile and admin apps talk only to the Heloyu API (`/v1/auth/*`). The API calls GoTrue over the internal network. GoTrue is reachable publicly only for `/authorize`, `/callback` and `/.well-known/jwks.json` (OAuth redirects). In production the reverse proxy must expose only those paths.
3. **Token signing.** GoTrue signs access tokens with an **ES256** key (`GOTRUE_JWT_KEYS`). The API verifies them against GoTrue's JWKS, accepting **only ES256**, with an issuer, the audience `authenticated` and the claims `sub`, `session_id` and `exp`. Access tokens live for 15 minutes.
4. **Admin calls.** The API calls the GoTrue admin API with short-lived (60 s) HS256 `service_role` tokens signed by a **verify-only symmetric key** with its own `kid` (`heloyu-api-service`), also listed in `GOTRUE_JWT_KEYS`. Symmetric keys never appear in the JWKS. GoTrue's legacy `GOTRUE_JWT_SECRET` is random and unknown to the API, so the no-`kid` fallback can't be used by anyone.
5. **Email is sent by Heloyu, not GoTrue.** Registration and recovery use the admin `generate_link`, which returns a hashed token and a 6-digit code without sending mail. The API renders a localised (EN/AR) email and sends it through SMTP (Mailpit in development and test). A Resend adapter exists behind configuration. GoTrue has no SMTP configured.
6. **Verification by code, bound to the registering device.** The app shows code entry; the email also carries the code. Verification requires the device binding secret created at registration: its SHA-256 is stored with the pending registration. This defeats pre-registration takeover, where someone registers your email and waits for you to click the link.
7. **Revocation.**
   - Sign-out calls GoTrue `/logout`, which kills the refresh family.
   - The API also denylists the `session_id` in Redis for the remaining access-token lifetime.
   - "Sign out everywhere" and password changes set a per-user `revoked_before` time.
   - Restriction and deletion **ban** the GoTrue user, which blocks refresh and sign-in, and revoke at the API.
8. **External sign-in** uses GoTrue's PKCE flow: the API returns the `/authorize` URL, the app opens it, and GoTrue redirects to `heloyu://auth/callback?code=…`. The app sends the code and verifier to the API, which exchanges them. New external users start as `pending_eligibility` until they give a date of birth, the 18+ attestation and consent.

## Spike evidence (local experiment, 2026-12-19, throwaway stack, nothing kept)

| Check                                        | Result                                                                                                                                                                                                                                   |
| -------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Migrations against a separate database       | 78 applied. GoTrue needs a `postgres` role to exist (NOLOGIN is enough).                                                                                                                                                                 |
| JWKS                                         | Only the EC public key; private `d` absent; the symmetric service key absent                                                                                                                                                             |
| Access token                                 | `alg ES256`, `kid` set; claims `sub, aud, role, aal, session_id`; TTL 900 s; verified with PyJWT                                                                                                                                         |
| Admin API with the service-`kid` HS256 token | 200. Same key without `kid`: 403. Wrong role: 403.                                                                                                                                                                                       |
| Unconfirmed sign-in                          | 400 `email_not_confirmed`                                                                                                                                                                                                                |
| Wrong password and unknown email             | Identical `invalid_credentials`                                                                                                                                                                                                          |
| `generate_link` signup                       | Sends no mail; returns `hashed_token` and `email_otp`. Repeating it on an unconfirmed email replaces the token but **keeps the first password**, so the API replaces unconfirmed accounts. On a confirmed email: 422 `email_exists`.     |
| Verification by `token_hash` or 6-digit code | Works; single use                                                                                                                                                                                                                        |
| Wrong codes                                  | GoTrue keeps answering 403 for 12 wrong codes from one IP and never locks out. **The API must limit attempts per email.**                                                                                                                |
| Refresh rotation                             | A new token each time; reusing the immediate parent is tolerated (concurrency); **reusing an older token revokes the whole family** (`refresh_token_already_used`)                                                                       |
| `/logout?scope=global`                       | Refresh fails afterwards. An already-issued access token is still a valid JWT, hence the API denylist.                                                                                                                                   |
| No admin "sign out user" endpoint            | Bans are used: `user_banned` on refresh and sign-in                                                                                                                                                                                      |
| Admin delete                                 | Sign-in and refresh rejected                                                                                                                                                                                                             |
| Password change via `/user`                  | Other sessions are **not** revoked by GoTrue; the API calls `/logout?scope=others` and sets `revoked_before`                                                                                                                             |
| TOTP                                         | Enrol, challenge and verify; `aal2` with `amr [password, totp]`; `aal2` survives refresh. **The same code can be replayed inside its window**, so the API keeps a Redis replay guard.                                                    |
| External OAuth, PKCE                         | Wrong verifier `bad_code_verifier`; codes single use; a `redirect_to` not on the allow-list falls back to `heloyu://auth/callback`                                                                                                       |
| Linking                                      | A verified provider email auto-links to a confirmed account. An unverified provider email is refused (`provider_email_needs_verification`). A provider sign-in onto an **unconfirmed** password account removes the squatter's password. |
| Custom OIDC providers                        | Require HTTPS, so they can't be used with a local mock                                                                                                                                                                                   |
| Google provider                              | Issuer hard-coded to `accounts.google.com`, so it can't be mocked                                                                                                                                                                        |

## Testing consequence

Automated tests use GoTrue's `keycloak` external provider, pointed at a small test-only mock OAuth server (`infrastructure/test/mock-oauth/server.py`). It exercises the same external-provider path (authorize, callback, PKCE exchange, linking). Real Google sign-in is verified manually on the emulator. Apple is configuration-only: there are no credentials.

## Alternatives considered

- **GoTrue sends email through a Send Email hook.** HTTP hooks may only target `localhost` or `host.docker.internal` over HTTP, which doesn't fit the compose network. Heloyu-sent email also gives localised templates under our own tests.
- **The API verifies tokens with the shared HS256 secret.** That is a weaker key separation. ES256 with JWKS lets the API hold no signing key at all.
- **Hosted Supabase.** Rejected for Phase 3: no cost and no production decision yet (DEC-04). The BFF keeps that move open.

## Consequences

- The API owns all rate limits: GoTrue sees one client IP.
- The production reverse proxy must restrict GoTrue paths (documented in `docs/environment.md`).
- Email deep links use the custom scheme for now; HTTPS App Links need a production domain, which is a later decision.
