# Heloyu — rules for all development

These rules are mandatory for every contributor, human or AI agent, in every part of this repository. Nested instruction files (`apps/*/AGENTS.md` and any added later) add detail for their area; they never relax these rules, and where they conflict, this file wins.

Testing details, commands and conventions: [docs/testing.md](docs/testing.md).

## Before implementing a feature

1. **Write acceptance criteria first**: observable behaviour, inputs, outputs, error cases, permissions, and EN/AR expectations. Put them in the task or PR description before writing code.
2. Identify the tests that will prove each criterion (unit, integration, end to end) and where they will live.

## While implementing

3. **Test every meaningful business function and user-facing behaviour.** For each, cover:
   - successful operations;
   - invalid inputs and validation errors;
   - edge cases (empty, boundary, duplicate, concurrent, unicode/Arabic text);
   - permissions and authorisation (who may and may not do it);
   - failure scenarios (dependency down, timeout, partial failure).
4. **Test across layers**: frontend (mobile/admin), backend API, and database/Redis integration, plus the API contract between them (`packages/api-client/openapi.json`).
5. **Fixing a bug starts with a failing regression test** that reproduces it; the fix makes it pass.
6. **Mock only true externals** (third-party APIs, payment, email, push, AI providers). Use the isolated test PostgreSQL/Redis for our own data layer. Never use production credentials or real user data in tests.
7. **Never point tests or destructive commands at development or production services.** Use `make test-db-reset`, which is guarded, and never write ad-hoc `DROP`/`FLUSHDB`.

## After each implementation step

8. **Run the relevant automated tests** (`make test-unit`, `make test-integration`, `make test-admin`, `make test-mobile`, `make test-mobile-e2e` as applicable) and fix failures before moving on.
9. **Keep the application runnable** at every step: the dev stack (`make up`), the admin (`make admin`) and the mobile development build on the Android emulator (`make mobile`) must keep working.
10. **Test user-facing features on the Android emulator**, manually and with Maestro flows in `apps/mobile/.maestro/`.
11. **Validate UI against the official 27-page Heloyu Design V3** (`Doc/Heloyu — Design V3.pdf`): colours, type, spacing, components and copy. Use `@heloyu/design-tokens`; never hard-code design values.
12. **Validate English (LTR) and Arabic (RTL)** wherever there is UI or user-facing text: translations complete, layout mirrored, no clipped or misaligned text.

## Quality gates

13. **Never proceed to the next feature while relevant tests are failing.**
14. **Never report a test as passed unless it was actually executed** in this change, and report skipped or unexecuted suites explicitly. Never claim CI passed unless it ran on GitHub.
15. **Coverage**: at least 80% of meaningful business logic (enforced by `make coverage` and CI). Authentication, matching, permissions, privacy and safety logic need stronger coverage: every branch and every denial path. Do not write meaningless tests to raise coverage, and do not exclude real logic from coverage or weaken assertions to pass a gate.
16. A feature is complete only when all criteria in [docs/testing.md — Feature completion criteria](docs/testing.md#feature-completion-criteria) are met.

## Commands

```bash
make test-unit         # backend, shared packages, mobile component tests (no services)
make test-integration  # isolated test Postgres/Redis/API: backend integration + live API contract
make test-mobile       # mobile Jest + React Native Testing Library
make test-admin        # admin Playwright end-to-end (test API)
make test-mobile-e2e   # Maestro on the Android emulator (test API)
make test              # unit + integration (full non-device regression suite)
make test-e2e          # admin + mobile end to end
make coverage          # all unit + integration suites with coverage gates
make check             # lint, format, types, coverage gates, admin build
```
