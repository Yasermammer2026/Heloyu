import assert from 'node:assert/strict';
import { test } from 'node:test';

import { color, cssVariables, palette, radius, space, toKebabCase } from './index.ts';

test('V3 semantic colours map to the official palette', () => {
  assert.equal(color.you, '#FF6A3D');
  assert.equal(color.partner, '#0B5D57');
  assert.equal(color.ai, palette.lilac);
});

test('cssVariables exposes colour, spacing and font variables', () => {
  const vars = cssVariables();
  assert.equal(vars['--hy-color-you'], '#FF6A3D');
  assert.equal(vars['--hy-space-md'], '16px');
  assert.match(vars['--hy-font-family'] ?? '', /^Figtree/);
});

test('every token becomes a lowercase kebab-case CSS variable with px units for lengths', () => {
  const vars = cssVariables();
  for (const name of Object.keys(vars)) assert.match(name, /^--hy-[a-z]+(-[a-z0-9]+)*$/);
  assert.equal(
    Object.keys(vars).length,
    Object.keys(color).length + Object.keys(space).length + Object.keys(radius).length + 1,
  );
  assert.equal(vars['--hy-radius-full'], '9999px');
});

test('toKebabCase converts camelCase names', () => {
  assert.equal(toKebabCase('deepTeal'), 'deep-teal');
  assert.equal(toKebabCase('you'), 'you');
});
