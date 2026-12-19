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

8. **Run the relevant automated tests, by tier** ([docs/testing.md — Fast workflow and tiers](docs/testing.md#fast-workflow-and-tiers)), and fix failures before moving on:
   - **Tier 1, after each edit:** `make test-changed`. It runs only the checks your changes affect, and falls back to the full `make check` for shared configuration or anything it cannot classify.
   - **Tier 2, before reporting a step or feature:** `make check`, plus `make test-mobile-e2e FLOWS="<affected flows>"` and/or `make test-admin` for user-facing changes.
   - **Tier 3, at milestone completion:** `make gate`, which runs check plus every end-to-end suite. Releases use `make release-gate`, which reuses nothing.
9. **Keep the application runnable** at every step: the dev stack (`make up`), the admin (`make admin`) and the mobile development build on the Android emulator (`make mobile`) must keep working.
10. **Test user-facing features on the Android emulator**, manually and with Maestro flows in `apps/mobile/.maestro/`.
11. **Validate UI against the official 27-page Heloyu Design V3** (`Doc/Heloyu — Design V3.pdf`): colours, type, spacing, components and copy. Use `@heloyu/design-tokens`; never hard-code design values.
12. **Validate English (LTR) and Arabic (RTL)** wherever there is UI or user-facing text: translations complete, layout mirrored, no clipped or misaligned text.

## Quality gates

13. **Never proceed to the next feature while relevant tests are failing.** Don't rerun a gate that has already passed for the identical tree and environment: the stamp reuse (`REUSED`) is the evidence. Report reused results as reused, not as fresh runs. End-to-end suites (Playwright, Maestro) are never reused, and release validation (`make release-gate`) always runs everything fresh. Never add reuse to a gate in any other way, and never shortcut a failing or interrupted gate.
14. **Never report a test as passed unless it was actually executed** in this change, and report skipped or unexecuted suites explicitly. Never claim CI passed unless it ran on GitHub.
15. **Coverage**: at least 80% of meaningful business logic (enforced by `make coverage` and CI). Authentication, matching, permissions, privacy and safety logic need stronger coverage: every branch and every denial path. Do not write meaningless tests to raise coverage, and do not exclude real logic from coverage or weaken assertions to pass a gate.
16. A feature is complete only when all criteria in [docs/testing.md — Feature completion criteria](docs/testing.md#feature-completion-criteria) are met.

## Commands

```bash
make test-changed      # Tier 1: only what your changes affect (DRY_RUN=1 shows the plan; BASE=origin/main for a branch)
make check             # Tier 2: lint, format, types, every unit + integration suite with coverage gates, admin build (parallel)
make gate              # Tier 3 (milestone): check + admin and mobile end to end on one test stack
make release-gate      # release: gate with nothing reused (RELEASE=1)

make test-unit         # backend, shared packages, mobile component tests, script tests (no services)
make test-integration  # isolated test Postgres/Redis/API: backend integration + live API contract
make test-mobile       # mobile Jest + React Native Testing Library
make test-admin        # admin Playwright end-to-end (test API)
make test-mobile-e2e   # Maestro on the Android emulator (test API); FLOWS="foundation design-system", TAGS=smoke
make test              # unit + integration (full non-device regression suite)
make test-e2e          # admin, then mobile end to end, on one test stack (always fresh)
make coverage          # all unit + integration suites with coverage gates
FORCE=1 make check     # rerun a gate even if this exact tree already passed it
```
