import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { test } from 'node:test';

// CI checks the repository out from git, so a script's executable bit must be recorded in git itself.
// Regression (2026-12-21): every script was committed as 100644 from a checkout with core.fileMode=false,
// and GitHub Actions failed with "scripts/auth-keys.sh: Permission denied".
test('every tracked script under scripts/ is executable in git', () => {
  const entries = execFileSync('git', ['ls-files', '-s', '--', 'scripts/*.sh'], { encoding: 'utf8' })
    .trim()
    .split('\n')
    .filter(Boolean)
    .map((line) => {
      const [mode, , , path] = line.split(/\s+/);
      return { mode, path };
    });
  assert.ok(entries.length > 0, 'expected shell scripts under scripts/');
  assert.deepEqual(
    entries.filter((entry) => entry.mode !== '100755').map((entry) => entry.path),
    [],
  );
});
