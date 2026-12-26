import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

import {
  changedFiles,
  type Context,
  FEATURE_FLOWS,
  integrationTestsFor,
  loadContext,
  main,
  planFor,
} from './affected.mts';

const all = () => true;
/** A small, fixed repository picture, so these tests don't change when flows or modules are added. */
const context: Context = {
  flows: ['auth-email', 'design-system', 'foundation', 'journey', 'language-switch', 'profile', 'safety'],
  flowUses: {
    'auth-email': ['scripts/mailpit-code.js', 'subflows/enter-code.yaml', 'subflows/sign-in.yaml'],
    'design-system': ['subflows/settle.yaml'],
    foundation: [],
    journey: ['subflows/enter-code.yaml', 'subflows/settle.yaml'],
    'language-switch': ['subflows/settle.yaml'],
    profile: ['scripts/ready-account.js', 'subflows/sign-in.yaml'],
    safety: ['scripts/ready-account.js', 'subflows/sign-in.yaml'],
  },
  features: ['auth', 'home', 'profile', 'safety'],
  covers: {
    'tests/integration/test_auth_flows.py': ['auth', 'accounts'],
    'tests/integration/test_privacy.py': ['privacy'],
    'tests/integration/test_safety.py': ['safety', 'accounts'],
    'tests/integration/test_worker.py': ['health'],
  },
  imports: { accounts: ['audit'], auth: ['accounts'], privacy: ['safety', 'accounts'], safety: ['accounts'] },
};
const plan = (files: string[], exists = all) => planFor(files, exists, context);
const commands = (files: string[], exists = all) => plan(files, exists).steps.map((step) => step.command);
const has = (list: string[], fragment: string) => list.some((command) => command.includes(fragment));

test('no changes: nothing to run', () => {
  const plan = planFor([], all, context);
  assert.equal(plan.full, false);
  assert.deepEqual(plan.steps, []);
  assert.match(plan.notes.join(), /nothing to run/);
});

test('blank lines and duplicates are ignored', () => {
  assert.deepEqual(plan(['', '  ']).steps, []);
  const once = commands(['docs/testing.md', 'docs/testing.md']);
  assert.equal(once.length, 1);
});

test('documentation only: formatting check, no tests', () => {
  const list = commands(['docs/testing.md', 'AGENTS.md', 'apps/mobile/AGENTS.md']);
  assert.equal(list.length, 1);
  assert.match(list[0] ?? '', /^pnpm exec prettier --check --ignore-unknown /);
});

test('one mobile source file: related Jest tests, lint of that file, types, design-system flow suggested', () => {
  const result = plan(['apps/mobile/src/ui/toggle.tsx']);
  const list = result.steps.map((step) => step.command);
  assert.equal(result.full, false);
  assert.ok(has(list, "jest --findRelatedTests 'src/ui/toggle.tsx' --passWithNoTests"));
  assert.ok(has(list, "eslint 'src/ui/toggle.tsx'"));
  assert.ok(has(list, '@heloyu/mobile typecheck'));
  assert.ok(!has(list, 'make check'));
  assert.ok(!has(list, 'pytest') && !has(list, 'api-test'));
  assert.match(result.notes.join(), /FLOWS="design-system"/);
});

test('shared mobile code and unlisted routes suggest every Maestro flow', () => {
  const every = /FLOWS="auth-email design-system foundation journey language-switch profile safety"/;
  for (const file of [
    'src/app/index.tsx',
    'src/app/(app)/_layout.tsx',
    'src/lib/api.ts',
    'src/providers/i18n.ts',
  ])
    assert.match(plan([`apps/mobile/${file}`]).notes.join(), every, file);
});

test('a feature folder suggests only the flows that use it', () => {
  assert.match(
    plan(['apps/mobile/src/features/safety/x.tsx']).notes.join(),
    /FLOWS="journey profile safety"/,
  );
  assert.match(
    plan(['apps/mobile/src/features/home/hub.tsx']).notes.join(),
    /FLOWS="auth-email journey profile safety"/,
  );
});

test('an unmapped feature folder suggests every flow (and the mapping test below asks for an entry)', () => {
  assert.match(
    plan(['apps/mobile/src/features/brand-new/x.tsx']).notes.join(),
    /FLOWS="auth-email design-system/,
  );
});

test('routes map to their feature flows; dev routes to the showcase flows', () => {
  assert.match(
    plan(['apps/mobile/src/app/(app)/profile.tsx']).notes.join(),
    /FLOWS="auth-email journey profile safety"/,
  );
  assert.match(
    plan(['apps/mobile/src/app/(auth)/sign-in.tsx']).notes.join(),
    /FLOWS="auth-email journey profile safety"/,
  );
  assert.match(
    plan(['apps/mobile/src/app/(dev)/showcase.tsx']).notes.join(),
    /FLOWS="design-system foundation"/,
  );
  assert.match(plan(['apps/mobile/src/app/(dev)/safety-demo.tsx']).notes.join(), /FLOWS="safety"/);
});

test('a deleted mobile file runs the whole mobile suite (related tests cannot be found for it)', () => {
  const list = commands(['apps/mobile/src/ui/old.tsx'], () => false);
  assert.ok(has(list, 'pnpm --filter @heloyu/mobile exec jest'));
  assert.ok(!has(list, 'findRelatedTests'));
  assert.ok(!has(list, 'prettier'), 'deleted files are not passed to Prettier');
});

test('renames count as delete + add', () => {
  const exists = (file: string) => file.endsWith('new.tsx');
  const list = commands(['apps/mobile/src/ui/old.tsx', 'apps/mobile/src/ui/new.tsx'], exists);
  assert.ok(has(list, 'pnpm --filter @heloyu/mobile exec jest'), 'the deleted side forces the whole suite');
  assert.ok(has(list, "'apps/mobile/src/ui/new.tsx'"), 'the new file is format-checked');
});

test('mobile app configuration runs the whole mobile suite', () => {
  const list = commands(['apps/mobile/jest.setup.ts']);
  assert.ok(has(list, 'pnpm --filter @heloyu/mobile exec jest'));
  assert.ok(has(list, 'pnpm --filter @heloyu/mobile lint'));
});

test('backend unit test only: backend lint, types and unit tests, no test stack', () => {
  const list = commands(['services/api/tests/unit/test_health.py']);
  assert.ok(has(list, 'api-lint api-typecheck'));
  assert.ok(has(list, 'make --no-print-directory api-test'));
  assert.ok(!has(list, 'test-integration'));
});

test('backend module: unit tests plus only the integration files that cover it or an importer', () => {
  const list = commands(['services/api/src/heloyu/modules/health/router.py']);
  assert.ok(has(list, 'api-test test-integration-only TESTS="tests/integration/test_worker.py"'));
  assert.ok(!has(list, 'mobile'));
  // safety is imported by privacy, so its change also runs the privacy tests; auth is untouched.
  const safety = commands(['services/api/src/heloyu/modules/safety/service.py']);
  assert.ok(has(safety, 'TESTS="tests/integration/test_privacy.py tests/integration/test_safety.py"'));
  // audit is imported (through accounts) by everything here.
  const audit = commands(['services/api/src/heloyu/modules/audit/service.py']);
  assert.ok(has(audit, 'test-integration-only'));
  assert.ok(
    !has(audit, 'api-test test-integration '),
    'every file covering an importer, not the whole target',
  );
});

test('a changed integration test file runs just that file', () => {
  const list = commands(['services/api/tests/integration/test_worker.py']);
  assert.ok(has(list, 'TESTS="tests/integration/test_worker.py"'));
});

test('shared backend code runs every integration test', () => {
  for (const file of [
    'services/api/src/heloyu/core/auth.py',
    'services/api/src/heloyu/infrastructure/db.py',
    'services/api/src/heloyu/models.py',
    'services/api/migrations/versions/0009_x.py',
    'services/api/tests/conftest.py',
    'services/api/tests/integration/conftest.py',
    'services/api/tests/support/accounts.py',
  ])
    assert.ok(has(commands([file]), 'api-test test-integration'), file);
});

test('a module no integration test covers runs them all', () => {
  assert.equal(integrationTestsFor(new Set(['matching']), new Set(), context), undefined);
});

test('the repository: every flow and feature folder is mapped, every integration file declares known modules', () => {
  const repo = loadContext();
  assert.ok(repo.flows.length >= 10, 'flows are read from apps/mobile/.maestro');
  assert.ok(!repo.flows.some((flow) => flow.startsWith('screenshots-') || flow === 'config'));
  for (const feature of repo.features)
    assert.ok(FEATURE_FLOWS[feature], `map features/${feature} in FEATURE_FLOWS`);
  const mapped = new Set([
    ...Object.values(FEATURE_FLOWS).flat(),
    'foundation',
    'design-system',
    'language-switch',
  ]);
  for (const flow of repo.flows)
    assert.ok(mapped.has(flow), `flow ${flow} is selected by no feature or route`);
  for (const flows of Object.values(FEATURE_FLOWS))
    for (const flow of flows)
      assert.ok(repo.flows.includes(flow), `FEATURE_FLOWS names a missing flow: ${flow}`);
  const known = new Set([...Object.keys(repo.imports), 'infrastructure']);
  for (const [file, modules] of Object.entries(repo.covers)) {
    assert.ok(modules.length > 0, `${file} needs pytest.mark.covers(...)`);
    for (const module of modules) assert.ok(known.has(module), `${file} covers unknown module ${module}`);
  }
  for (const module of Object.keys(repo.imports))
    assert.ok(
      Object.values(repo.covers).some((covered) => covered.includes(module)) ||
        Object.entries(repo.imports).some(
          ([other, imported]) => imported.includes(module) && other !== module,
        ),
      `module ${module} is covered by no integration test file`,
    );
});

test('a shared package runs its own checks plus mobile and admin, which import it', () => {
  const plan = planFor(['packages/design-tokens/src/index.ts'], all);
  const list = plan.steps.map((step) => step.command);
  assert.ok(has(list, '@heloyu/design-tokens test'));
  assert.ok(!has(list, '@heloyu/localization'));
  assert.ok(has(list, 'pnpm --filter @heloyu/mobile exec jest'));
  assert.ok(has(list, '@heloyu/admin typecheck'));
  assert.ok(!has(list, 'test-contract'));
  assert.match(plan.notes.join(), /make test-admin/);
});

test('the API client also runs the live contract', () => {
  const list = commands(['packages/api-client/openapi.json']);
  assert.ok(has(list, 'test-contract'));
});

test('admin changes: admin lint and types, Playwright suggested', () => {
  const plan = planFor(['apps/admin/src/app/[lang]/page.tsx'], all);
  assert.ok(plan.steps.some((step) => step.command.includes('@heloyu/admin lint')));
  assert.match(plan.notes.join(), /make test-admin/);
});

test('a flow suggests itself; a subflow or script, only the flows that use it; config, every flow', () => {
  assert.match(plan(['apps/mobile/.maestro/foundation.yaml']).notes.join(), /FLOWS="foundation"/);
  assert.match(
    plan(['apps/mobile/.maestro/subflows/settle.yaml']).notes.join(),
    /FLOWS="design-system journey language-switch"/,
  );
  assert.match(
    plan(['apps/mobile/.maestro/scripts/ready-account.js']).notes.join(),
    /FLOWS="profile safety"/,
  );
  assert.match(plan(['apps/mobile/.maestro/config.yaml']).notes.join(), /FLOWS="auth-email design-system/);
  assert.equal(plan(['apps/mobile/.maestro/screenshots-auth.yaml']).notes.length, 0);
});

test('script changes run the script tests', () => {
  const list = commands(['scripts/affected.mts']);
  assert.ok(has(list, 'node --test scripts/*.test.mts'));
});

test('shared configuration falls back to the full gate', () => {
  for (const file of [
    'pnpm-lock.yaml',
    'Makefile',
    'compose.test.yaml',
    '.github/workflows/ci.yml',
    'services/api/uv.lock',
  ]) {
    const plan = planFor([file, 'apps/mobile/src/ui/toggle.tsx']);
    assert.equal(plan.full, true, file);
    assert.deepEqual(
      plan.steps.map((step) => step.command),
      ['make check'],
    );
    assert.match(plan.reasons.join(), /shared configuration/);
  }
});

test('unclassified paths fall back to the full gate', () => {
  for (const file of ['content/lessons.json', 'packages/new-package/src/index.ts', 'top-level.txt']) {
    const plan = planFor([file]);
    assert.equal(plan.full, true, file);
    assert.match(plan.reasons.join(), /not classified/);
  }
});

test('paths with spaces and quotes are shell-quoted', () => {
  const list = commands(["apps/mobile/src/ui/it's a file.tsx"]);
  assert.ok(has(list, `'src/ui/it'\\''s a file.tsx'`));
});

test('combined changes run each area once, in a stable order', () => {
  const list = commands([
    'services/api/tests/unit/test_health.py',
    'apps/mobile/src/ui/toggle.tsx',
    'packages/localization/src/resources.ts',
  ]);
  assert.equal(list.filter((command) => command.includes('@heloyu/mobile exec jest')).length, 1);
  assert.ok(!has(list, 'findRelatedTests'), 'a package change widens mobile to the whole suite');
  assert.ok(has(list, 'api-test'));
  assert.ok(has(list, '@heloyu/localization test'));
});

test('changedFiles lists unstaged, staged and untracked files, including odd names', () => {
  const dir = mkdtempSync(join(tmpdir(), 'affected-'));
  try {
    const git = (...args: string[]) => execFileSync('git', args, { cwd: dir, stdio: 'pipe' });
    git('init', '-q');
    git(
      '-c',
      'user.name=t',
      '-c',
      'user.email=t@example.invalid',
      'commit',
      '-q',
      '--allow-empty',
      '-m',
      'base',
    );
    writeFileSync(join(dir, 'staged.md'), 'a');
    git('add', 'staged.md');
    writeFileSync(join(dir, 'with space é.md'), 'b');
    writeFileSync(join(dir, '.gitignore'), 'ignored.txt\n');
    writeFileSync(join(dir, 'ignored.txt'), 'c');
    const files = changedFiles('HEAD', dir).sort();
    assert.deepEqual(files, ['.gitignore', 'staged.md', 'with space é.md']);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

const io = (changed: string[], exitCodes: number[] = []) => {
  const lines: string[] = [];
  const ran: string[] = [];
  return {
    lines,
    ran,
    io: {
      changed: () => changed,
      run: (command: string) => {
        ran.push(command);
        return exitCodes[ran.length - 1] ?? 0;
      },
      log: (line: string) => lines.push(line),
    },
  };
};

test('DRY_RUN prints the plan and runs nothing', () => {
  const fake = io(['Makefile']);
  assert.equal(main({ DRY_RUN: '1' }, fake.io), 0);
  assert.deepEqual(fake.ran, []);
  assert.match(
    fake.lines.join('\n'),
    /changes since HEAD[\s\S]*why full: shared configuration changed: Makefile[\s\S]*make check/,
  );
});

test('runs every step, reports FRESH success, honours BASE', () => {
  const fake = io(['docs/testing.md']);
  assert.equal(main({ BASE: 'origin/main' }, fake.io), 0);
  assert.equal(fake.ran.length, 1);
  assert.match(fake.lines.join('\n'), /changes since origin\/main[\s\S]*1 step\(s\) passed \(FRESH\)/);
});

test('a failing step fails the run but the remaining steps still run', () => {
  const fake = io(['services/api/tests/unit/test_health.py'], [1, 0]);
  assert.equal(main({}, fake.io), 1);
  assert.equal(fake.ran.length, 3); // formatting, backend lint + types, unit tests
  assert.match(fake.lines.at(-1) ?? '', /FAILED: formatting/);
});

test('E2E=1 adds the admin end-to-end suite when the admin is affected, and only then', () => {
  const admin = io(['apps/admin/src/app/page.tsx']);
  main({ E2E: '1', DRY_RUN: '1' }, admin.io);
  assert.match(admin.lines.join('\n'), /admin end to end: make --no-print-directory test-admin/);
  const docs = io(['docs/testing.md']);
  main({ E2E: '1', DRY_RUN: '1' }, docs.io);
  assert.doesNotMatch(docs.lines.join('\n'), /test-admin/);
});
