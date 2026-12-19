import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

import { changedFiles, main, planFor } from './affected.mts';

const all = () => true;
const commands = (files: string[], exists = all) => planFor(files, exists).steps.map((step) => step.command);
const has = (list: string[], fragment: string) => list.some((command) => command.includes(fragment));

test('no changes: nothing to run', () => {
  const plan = planFor([]);
  assert.equal(plan.full, false);
  assert.deepEqual(plan.steps, []);
  assert.match(plan.notes.join(), /nothing to run/);
});

test('blank lines and duplicates are ignored', () => {
  assert.deepEqual(planFor(['', '  ']).steps, []);
  const once = commands(['docs/testing.md', 'docs/testing.md']);
  assert.equal(once.length, 1);
});

test('documentation only: formatting check, no tests', () => {
  const list = commands(['docs/testing.md', 'AGENTS.md', 'apps/mobile/AGENTS.md']);
  assert.equal(list.length, 1);
  assert.match(list[0] ?? '', /^pnpm exec prettier --check --ignore-unknown /);
});

test('one mobile source file: related Jest tests, lint of that file, types, design-system flow suggested', () => {
  const plan = planFor(['apps/mobile/src/ui/toggle.tsx'], all);
  const list = plan.steps.map((step) => step.command);
  assert.equal(plan.full, false);
  assert.ok(has(list, "jest --findRelatedTests 'src/ui/toggle.tsx' --passWithNoTests"));
  assert.ok(has(list, "eslint 'src/ui/toggle.tsx'"));
  assert.ok(has(list, '@heloyu/mobile typecheck'));
  assert.ok(!has(list, 'make check'));
  assert.ok(!has(list, 'pytest') && !has(list, 'api-test'));
  assert.match(plan.notes.join(), /FLOWS="design-system"/);
});

test('mobile screen or lib changes suggest every Maestro flow', () => {
  const plan = planFor(['apps/mobile/src/app/index.tsx'], all);
  assert.match(plan.notes.join(), /FLOWS="foundation language-switch design-system"/);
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

test('backend module: unit + integration + live contract on the test stack', () => {
  const list = commands(['services/api/src/heloyu/modules/health/router.py']);
  assert.ok(has(list, 'api-test test-integration'));
  assert.ok(!has(list, 'mobile'));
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

test('a top-level Maestro flow suggests only that flow; a subflow suggests every flow', () => {
  assert.match(planFor(['apps/mobile/.maestro/foundation.yaml']).notes.join(), /FLOWS="foundation"/);
  assert.match(
    planFor(['apps/mobile/.maestro/subflows/settle.yaml']).notes.join(),
    /FLOWS="foundation language-switch design-system"/,
  );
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
