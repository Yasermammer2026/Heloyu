// Tier-1 test selection: maps changed files to the smallest set of checks that covers them.
// `make test-changed` runs it; `DRY_RUN=1` prints the plan only. Anything it cannot classify falls back to the
// full `make check`, so an unknown change is never under-tested. See docs/testing.md#fast-workflow-and-tiers.
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';

export type Step = { name: string; command: string };
export type Plan = { full: boolean; reasons: string[]; steps: Step[]; notes: string[] };

/** Files whose change can affect every suite: always run the full gate. */
const GLOBAL_CONFIG = [
  /^package\.json$/,
  /^pnpm-lock\.yaml$/,
  /^pnpm-workspace\.yaml$/,
  /^tsconfig[^/]*\.json$/,
  /^eslint\.config\.[cm]?js$/,
  /^\.prettierrc[^/]*$/,
  /^\.prettierignore$/,
  /^\.nvmrc$/,
  /^\.editorconfig$/,
  /^Makefile$/,
  /^compose(\.test)?\.yaml$/,
  /^\.env\.example$/,
  /^\.github\//,
  /^infrastructure\//,
  /^services\/api\/(pyproject\.toml|uv\.lock|alembic\.ini)$/,
  /^scripts\/(with-test-env|test-stamp|parallelism)\.sh$/,
];

/** Documentation only: formatting is the only check. */
const DOCS = [
  /^docs\//,
  /^Doc\//,
  /^README\.md$/,
  /^AGENTS\.md$/,
  /^CLAUDE\.md$/,
  /(^|\/)AGENTS\.md$/,
  /\.gitignore$/,
];

const PACKAGES = ['api-client', 'design-tokens', 'localization'] as const;
const MAESTRO_FLOWS = ['foundation', 'language-switch', 'design-system'];

const quote = (file: string) => `'${file.replaceAll("'", "'\\''")}'`;
const within = (file: string, dir: string) => file.slice(dir.length);

/** Pure planning: no I/O except `exists`, injected so tests can model deleted files. */
export function planFor(changed: string[], exists: (file: string) => boolean = existsSync): Plan {
  const files = [...new Set(changed.map((file) => file.trim()).filter(Boolean))].sort();
  const plan: Plan = { full: false, reasons: [], steps: [], notes: [] };
  if (files.length === 0) {
    plan.notes.push('No changed files: nothing to run.');
    return plan;
  }

  const unknown: string[] = [];
  const global: string[] = [];
  let backendUnit = false;
  let backendIntegration = false;
  const packages = new Set<string>();
  let mobileAll = false;
  const mobileFiles: string[] = [];
  let admin = false;
  let scripts = false;
  const flows = new Set<string>();

  for (const file of files) {
    if (GLOBAL_CONFIG.some((pattern) => pattern.test(file))) global.push(file);
    else if (DOCS.some((pattern) => pattern.test(file))) continue;
    else if (file.startsWith('services/api/')) {
      backendUnit = true;
      if (!file.startsWith('services/api/tests/unit/')) backendIntegration = true;
    } else if (file.startsWith('packages/')) {
      const name = file.split('/')[1] ?? '';
      if ((PACKAGES as readonly string[]).includes(name)) packages.add(name);
      else unknown.push(file);
    } else if (file.startsWith('apps/mobile/.maestro/')) {
      const flow = /^apps\/mobile\/\.maestro\/([^/]+)\.yaml$/.exec(file)?.[1];
      if (flow && MAESTRO_FLOWS.includes(flow)) flows.add(flow);
      else for (const each of MAESTRO_FLOWS) flows.add(each); // subflows and config affect every flow
    } else if (file.startsWith('apps/mobile/src/')) {
      if (/\.(ts|tsx|js|jsx)$/.test(file) && exists(file)) mobileFiles.push(within(file, 'apps/mobile/'));
      else mobileAll = true; // deleted or non-code (e.g. JSON): run the whole suite
      if (/^apps\/mobile\/src\/(ui|dev)\//.test(file)) flows.add('design-system');
      else if (/^apps\/mobile\/src\/(app|lib|providers)\//.test(file))
        for (const each of MAESTRO_FLOWS) flows.add(each);
    } else if (file.startsWith('apps/mobile/')) {
      mobileAll = true; // app config: package.json, jest.setup.ts, metro/babel config, app.json, tsconfig
      for (const each of MAESTRO_FLOWS) flows.add(each);
    } else if (file.startsWith('apps/admin/')) admin = true;
    else if (file.startsWith('scripts/')) {
      scripts = true;
      if (file === 'scripts/mobile-e2e.sh' || file === 'scripts/mobile-preflight.sh')
        for (const each of MAESTRO_FLOWS) flows.add(each);
    } else unknown.push(file);
  }

  if (global.length > 0 || unknown.length > 0) {
    plan.full = true;
    if (global.length > 0) plan.reasons.push(`shared configuration changed: ${global.join(', ')}`);
    if (unknown.length > 0) plan.reasons.push(`not classified: ${unknown.join(', ')}`);
    plan.steps.push({ name: 'full gate (safe fallback)', command: 'make check' });
    return plan;
  }

  const existing = files.filter((file) => exists(file));
  if (existing.length > 0)
    plan.steps.push({
      name: 'formatting (changed files)',
      command: `pnpm exec prettier --check --ignore-unknown ${existing.map(quote).join(' ')}`,
    });

  if (backendUnit) {
    plan.steps.push({
      name: 'backend lint + types',
      command: 'make --no-print-directory api-lint api-typecheck',
    });
    if (backendIntegration)
      plan.steps.push({
        name: 'backend unit + integration + live contract',
        command: 'make --no-print-directory api-test test-integration',
      });
    else plan.steps.push({ name: 'backend unit tests', command: 'make --no-print-directory api-test' });
  }

  for (const name of [...packages].sort()) {
    plan.steps.push({
      name: `package ${name}`,
      command: `pnpm --filter @heloyu/${name} lint && pnpm --filter @heloyu/${name} typecheck && pnpm --filter @heloyu/${name} test`,
    });
  }
  if (packages.size > 0) {
    mobileAll = true; // mobile imports every shared package
    admin = true;
    if (packages.has('api-client'))
      plan.steps.push({ name: 'live API contract', command: 'make --no-print-directory test-contract' });
  }

  if (mobileAll || mobileFiles.length > 0) {
    plan.steps.push({ name: 'mobile types', command: 'pnpm --filter @heloyu/mobile typecheck' });
    if (mobileAll) {
      plan.steps.push({ name: 'mobile lint', command: 'pnpm --filter @heloyu/mobile lint' });
      plan.steps.push({ name: 'mobile Jest (all)', command: 'pnpm --filter @heloyu/mobile exec jest' });
    } else {
      const list = mobileFiles.map(quote).join(' ');
      plan.steps.push({
        name: 'mobile lint (changed files)',
        command: `pnpm --filter @heloyu/mobile exec eslint ${list}`,
      });
      plan.steps.push({
        name: 'mobile Jest (related tests)',
        command: `pnpm --filter @heloyu/mobile exec jest --findRelatedTests ${list} --passWithNoTests`,
      });
    }
  }

  if (admin) {
    plan.steps.push({
      name: 'admin lint + types',
      command: 'pnpm --filter @heloyu/admin lint && pnpm --filter @heloyu/admin typecheck',
    });
    plan.notes.push(
      'Admin affected: run `make test-admin` before finishing the step (or E2E=1 make test-changed).',
    );
  }

  if (scripts) plan.steps.push({ name: 'script tests', command: 'node --test scripts/*.test.mts' });

  if (flows.size > 0) {
    const selected = MAESTRO_FLOWS.filter((flow) => flows.has(flow));
    plan.notes.push(
      `Mobile UI affected: run \`make test-mobile-e2e FLOWS="${selected.join(' ')}"\` on the emulator.`,
    );
  }
  return plan;
}

/** Files changed since `base` (working tree vs base, so staged and unstaged) plus untracked files (honouring .gitignore). */
export function changedFiles(base: string, cwd = process.cwd()): string[] {
  const git = (...args: string[]) =>
    execFileSync('git', args, { cwd, encoding: 'utf8' }).split('\0').filter(Boolean);
  // -z keeps unusual names (spaces, quotes, non-ASCII) intact. Renames count as delete + add.
  return [
    ...git('diff', '--name-only', '-z', '--no-renames', base),
    ...git('ls-files', '-z', '--others', '--exclude-standard'),
  ];
}

export type Io = {
  changed: (base: string) => string[];
  run: (command: string) => number;
  log: (line: string) => void;
};

const defaultIo: Io = {
  changed: (base) => changedFiles(base),
  run: (command) => spawnSync('bash', ['-c', command], { stdio: 'inherit' }).status ?? 1,
  log: (line) => console.log(line),
};

/** Prints the plan and, unless DRY_RUN=1, runs every step. Returns the exit code (1 if any step failed). */
export function main(env: Record<string, string | undefined> = process.env, io: Io = defaultIo): number {
  const base = env.BASE || 'HEAD';
  const plan = planFor(io.changed(base));
  if (env.E2E === '1' && plan.notes.some((note) => note.startsWith('Admin affected')))
    plan.steps.push({ name: 'admin end to end', command: 'make --no-print-directory test-admin' });

  io.log(`Affected-test plan (changes since ${base}):`);
  for (const reason of plan.reasons) io.log(`  why full: ${reason}`);
  for (const step of plan.steps) io.log(`  - ${step.name}: ${step.command}`);
  for (const note of plan.notes) io.log(`  note: ${note}`);
  if (env.DRY_RUN === '1') return 0;

  const failed: string[] = [];
  for (const step of plan.steps) {
    io.log(`\n=== ${step.name}`);
    if (io.run(step.command) !== 0) failed.push(step.name);
  }
  io.log(
    failed.length === 0
      ? `\ntest-changed: ${plan.steps.length} step(s) passed (FRESH).`
      : `\ntest-changed: FAILED: ${failed.join(', ')}`,
  );
  return failed.length === 0 ? 0 : 1;
}

if (import.meta.main) process.exitCode = main();
