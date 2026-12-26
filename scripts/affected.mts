// Tier-1 test selection: maps changed files to the smallest set of checks that covers them.
// `make test-changed` runs it; `DRY_RUN=1` prints the plan only. Anything it cannot classify falls back to the
// full `make check`, so an unknown change is never under-tested. See docs/testing.md#fast-workflow-and-tiers.
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

export type Step = { name: string; command: string };
export type Plan = { full: boolean; reasons: string[]; steps: Step[]; notes: string[] };

/**
 * What the planner knows about the repository, read from disk by `loadContext` (tests pass their own):
 * - `flows`: the Maestro flows (`apps/mobile/.maestro/*.yaml`, without `config` and `screenshots-*`);
 * - `flowUses`: per flow, every subflow and script it runs, directly or through other subflows;
 * - `features`: the mobile feature folders (`apps/mobile/src/features/<name>/`);
 * - `covers`: per backend integration test file, the modules it declares with `pytest.mark.covers(...)`;
 * - `imports`: per backend module, the modules it imports.
 */
export type Context = {
  flows: string[];
  flowUses: Record<string, string[]>;
  features: string[];
  covers: Record<string, string[]>;
  imports: Record<string, string[]>;
};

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

/** Flows that sign up, sign in or pass the home screen: the auth screens and the signed-in shell run in all of them. */
const SIGNED_IN = [
  'auth-email',
  'auth-arabic',
  'onboarding',
  'campus',
  'journey',
  'profile',
  'safety',
  'questions',
];

/**
 * Which Maestro flows exercise each mobile feature folder. Every folder in `src/features/` must be listed (a script
 * test enforces it); a folder missing at run time suggests every flow, so nothing goes untested.
 */
/** The Phase 4 people flows: introductions, circles and rooms, driven by the test worker's matching pass. */
const PEOPLE = [
  'people',
  'people-not-now',
  'people-circle',
  'people-circle-backup',
  'people-second-circle',
  'people-second-partner',
  'people-break',
  'people-break-arabic',
];

const NOTICES = ['ai-notice', 'ai-notice-arabic'];
const PAGES = ['profile-page', 'profile-page-arabic'];

export const FEATURE_FLOWS: Record<string, string[]> = {
  auth: SIGNED_IN,
  home: [...SIGNED_IN, ...PEOPLE],
  onboarding: ['onboarding', 'auth-email', 'auth-arabic', 'campus', 'journey'],
  campus: ['campus', 'journey'],
  profile: [...PAGES, 'profile', 'safety', 'journey', 'auth-email', 'auth-arabic', 'onboarding'],
  safety: ['safety', 'journey', 'profile', 'people'],
  questions: [
    ...NOTICES,
    ...PAGES,
    'questions',
    'onboarding',
    'auth-email',
    'auth-arabic',
    'campus',
    'journey',
  ],
  // Shown in onboarding before the questions and inside How we match you.
  'ai-profile': [
    ...NOTICES,
    ...PAGES,
    'questions',
    'onboarding',
    'auth-email',
    'auth-arabic',
    'campus',
    'journey',
  ],
  // Introductions, rooms, Talk, Explore and your hello; the People home and its rooms show in every signed-in flow.
  introductions: [...PEOPLE, ...SIGNED_IN],
};

/** Route files and folders under `src/app/` (prefix match), most specific first. Unlisted routes suggest every flow. */
export const ROUTE_FLOWS: [prefix: string, flows: string[] | 'feature:auth' | 'all'][] = [
  ['(auth)/', 'feature:auth'],
  ['(app)/onboarding', FEATURE_FLOWS.onboarding ?? []],
  ['(app)/campus', FEATURE_FLOWS.campus ?? []],
  ['invite/', FEATURE_FLOWS.campus ?? []],
  ['(app)/(places)/', [...SIGNED_IN, ...PEOPLE]],
  ['(app)/finding', FEATURE_FLOWS.introductions ?? []],
  ['(app)/introduction/', FEATURE_FLOWS.introductions ?? []],
  ['(app)/room/', FEATURE_FLOWS.introductions ?? []],
  ['(app)/hello', FEATURE_FLOWS.introductions ?? []],
  ['(app)/profile', FEATURE_FLOWS.profile ?? []],
  ['(app)/questions', FEATURE_FLOWS.questions ?? []],
  ['(app)/how-we-match', FEATURE_FLOWS.questions ?? []],
  ['(app)/ai-help', FEATURE_FLOWS['ai-profile'] ?? []],
  ['(app)/deletion', ['profile']],
  ['(app)/eligibility', SIGNED_IN],
  ['(app)/restricted', ['safety']],
  ['(dev)/safety-demo', ['safety']],
  ['(dev)/', ['foundation', 'design-system']],
];

const quote = (file: string) => `'${file.replaceAll("'", "'\\''")}'`;
const within = (file: string, dir: string) => file.slice(dir.length);

/** Pure planning: no I/O except `exists`, injected so tests can model deleted files. */
export function planFor(
  changed: string[],
  exists: (file: string) => boolean = existsSync,
  context: Context = loadContext(),
): Plan {
  const MAESTRO_FLOWS = context.flows;
  const allFlows = (flows: Set<string>) => {
    for (const each of MAESTRO_FLOWS) flows.add(each);
  };
  const addFlows = (flows: Set<string>, names: readonly string[]) => {
    for (const each of names) if (MAESTRO_FLOWS.includes(each)) flows.add(each);
  };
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
  let backendAll = false; // every integration test (shared backend code changed)
  const backendModules = new Set<string>();
  const backendTests = new Set<string>();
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
      if (file.startsWith('services/api/tests/unit/')) continue;
      backendIntegration = true;
      const module = /^services\/api\/src\/heloyu\/modules\/([^/]+)\//.exec(file)?.[1];
      const test = /^services\/api\/(tests\/integration\/test_[^/]+\.py)$/.exec(file)?.[1];
      if (module) backendModules.add(module);
      else if (test) backendTests.add(test);
      else backendAll = true; // core, infrastructure, models, migrations, conftest, support, settings
    } else if (file.startsWith('packages/')) {
      const name = file.split('/')[1] ?? '';
      if ((PACKAGES as readonly string[]).includes(name)) packages.add(name);
      else unknown.push(file);
    } else if (file.startsWith('apps/mobile/.maestro/')) {
      const path = within(file, 'apps/mobile/.maestro/');
      const flow = /^([^/]+)\.yaml$/.exec(path)?.[1];
      if (flow && MAESTRO_FLOWS.includes(flow)) flows.add(flow);
      else if (flow?.startsWith('screenshots-'))
        continue; // review screenshots: run on demand, never selected
      else if (/^(subflows|scripts)\//.test(path)) {
        const users = MAESTRO_FLOWS.filter((each) => context.flowUses[each]?.includes(path));
        if (users.length > 0) addFlows(flows, users);
        else allFlows(flows); // a new or unused helper: run everything rather than nothing
      } else allFlows(flows); // config.yaml and anything else: every flow
    } else if (file.startsWith('apps/mobile/src/')) {
      if (/\.(ts|tsx|js|jsx)$/.test(file) && exists(file)) mobileFiles.push(within(file, 'apps/mobile/'));
      else mobileAll = true; // deleted or non-code (e.g. JSON): run the whole suite
      const source = within(file, 'apps/mobile/src/');
      const feature = /^features\/([^/]+)\//.exec(source)?.[1];
      const route = source.startsWith('app/') ? within(source, 'app/') : undefined;
      if (/^(ui|dev)\//.test(source)) flows.add('design-system');
      else if (feature) {
        const mapped = FEATURE_FLOWS[feature];
        if (mapped) addFlows(flows, mapped);
        else allFlows(flows); // unmapped feature: every flow, and the script test asks for a mapping
      } else if (route !== undefined) {
        const match = ROUTE_FLOWS.find(([prefix]) => route.startsWith(prefix));
        if (!match || match[1] === 'all') allFlows(flows);
        else addFlows(flows, match[1] === 'feature:auth' ? SIGNED_IN : match[1]);
      } else if (/^features\/README\.md$/.test(source)) continue;
      else allFlows(flows); // lib, providers, i18n and anything shared
    } else if (file.startsWith('apps/mobile/')) {
      mobileAll = true; // app config: package.json, jest.setup.ts, metro/babel config, app.json, tsconfig
      allFlows(flows);
    } else if (file.startsWith('apps/admin/')) admin = true;
    else if (file.startsWith('scripts/')) {
      scripts = true;
      if (file === 'scripts/mobile-e2e.sh' || file === 'scripts/mobile-preflight.sh') allFlows(flows);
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
    const tests = backendAll ? undefined : integrationTestsFor(backendModules, backendTests, context);
    if (backendIntegration && tests === undefined)
      plan.steps.push({
        name: 'backend unit + integration + live contract',
        command: 'make --no-print-directory api-test test-integration',
      });
    else if (backendIntegration && tests !== undefined && tests.length > 0)
      plan.steps.push({
        name: `backend unit + ${tests.length} integration file(s) + live contract`,
        command: `make --no-print-directory api-test test-integration-only TESTS="${tests.join(' ')}"`,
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
    const selected = [...MAESTRO_FLOWS].sort().filter((flow) => flows.has(flow));
    plan.notes.push(
      `Mobile UI affected: run \`make test-mobile-e2e FLOWS="${selected.join(' ')}"\` on the emulator.`,
    );
  }
  return plan;
}

/**
 * Integration test files for the changed backend modules: those declaring a changed module, or a module that
 * imports one (directly or not), plus changed test files. `undefined` means "run all" (a module no test covers).
 */
export function integrationTestsFor(
  modules: Set<string>,
  tests: Set<string>,
  context: Context,
): string[] | undefined {
  const closure = (start: string) => {
    const affected = new Set([start]);
    for (let grew = true; grew;) {
      grew = false;
      for (const [module, imported] of Object.entries(context.imports))
        if (!affected.has(module) && imported.some((each) => affected.has(each))) {
          affected.add(module);
          grew = true;
        }
    }
    return affected;
  };
  const selected = new Set(tests);
  for (const module of modules) {
    const affected = closure(module);
    const covering = Object.entries(context.covers)
      .filter(([, covered]) => covered.some((each) => affected.has(each)))
      .map(([test]) => test);
    if (covering.length === 0) return undefined; // nothing exercises it: run everything
    for (const test of covering) selected.add(test);
  }
  return [...selected].sort();
}

const listDir = (dir: string) => {
  try {
    return readdirSync(dir).sort();
  } catch {
    return [];
  }
};

/** Reads flows, feature folders, integration `covers` markers and module imports from the repository. */
export function loadContext(root = process.cwd()): Context {
  const maestro = join(root, 'apps/mobile/.maestro');
  const flows = listDir(maestro)
    .filter((name) => name.endsWith('.yaml') && name !== 'config.yaml' && !name.startsWith('screenshots-'))
    .map((name) => name.slice(0, -'.yaml'.length));
  const references = (path: string) => {
    try {
      return [
        ...readFileSync(join(maestro, path), 'utf8').matchAll(/(?:subflows|scripts)\/[\w.-]+\.(?:yaml|js)/g),
      ].map((match) => match[0]);
    } catch {
      return [];
    }
  };
  const flowUses: Record<string, string[]> = {};
  for (const flow of flows) {
    const seen = new Set<string>();
    const queue = references(`${flow}.yaml`);
    while (queue.length > 0) {
      const next = queue.shift() as string;
      if (seen.has(next)) continue;
      seen.add(next);
      if (next.startsWith('subflows/')) queue.push(...references(next));
    }
    flowUses[flow] = [...seen].sort();
  }
  const featuresDir = join(root, 'apps/mobile/src/features');
  const features = listDir(featuresDir).filter((name) => statSync(join(featuresDir, name)).isDirectory());

  const api = join(root, 'services/api');
  const covers: Record<string, string[]> = {};
  for (const name of listDir(join(api, 'tests/integration')).filter((each) => /^test_.*\.py$/.test(each))) {
    const text = readFileSync(join(api, 'tests/integration', name), 'utf8');
    const declared = /pytest\.mark\.covers\(([^)]*)\)/.exec(text)?.[1] ?? '';
    covers[`tests/integration/${name}`] = [...declared.matchAll(/"([\w]+)"/g)].map(
      (match) => match[1] as string,
    );
  }
  const modulesDir = join(api, 'src/heloyu/modules');
  const imports: Record<string, string[]> = {};
  for (const module of listDir(modulesDir).filter((name) => statSync(join(modulesDir, name)).isDirectory())) {
    const found = new Set<string>();
    const walk = (dir: string) => {
      for (const name of listDir(dir)) {
        const path = join(dir, name);
        if (statSync(path).isDirectory()) walk(path);
        else if (name.endsWith('.py'))
          for (const match of readFileSync(path, 'utf8').matchAll(/heloyu\.modules\.(\w+)/g))
            if (match[1] !== module) found.add(match[1] as string);
      }
    };
    if (module !== '__pycache__') {
      walk(join(modulesDir, module));
      imports[module] = [...found].sort();
    }
  }
  return { flows, flowUses, features, covers, imports };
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
