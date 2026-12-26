import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  color,
  contrastMinimum,
  contrastPairs,
  contrastRatio,
  cssVariables,
  elevation,
  motion,
  palette,
  radius,
  relativeLuminance,
  size,
  space,
  toKebabCase,
  tone,
  typography,
} from './index.ts';

test('V3 semantic colours map to the official palette', () => {
  assert.equal(color.you, '#FF6A3D');
  assert.equal(color.partner, '#0B5D57');
  assert.equal(color.highlight, '#FFC93C');
  assert.equal(color.ai, palette.lilac);
  assert.equal(color.text, '#15161A');
  assert.equal(color.background, '#FFF7EC');
});

test('every palette value is a #RRGGBB colour', () => {
  for (const [name, value] of Object.entries(palette)) assert.match(value, /^#[0-9A-F]{6}$/, name);
});

test('cssVariables exposes colour, spacing and font variables', () => {
  const vars = cssVariables();
  assert.equal(vars['--hy-color-you'], '#FF6A3D');
  assert.equal(vars['--hy-color-text-muted'], palette.stone);
  assert.equal(vars['--hy-space-md'], '16px');
  assert.match(vars['--hy-font-family'] ?? '', /^Figtree, 'IBM Plex Sans Arabic', /);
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

test('relative luminance and contrast follow WCAG 2.2 reference values', () => {
  assert.equal(relativeLuminance('#000000'), 0);
  assert.equal(relativeLuminance('#FFFFFF'), 1);
  assert.equal(contrastRatio('#000000', '#FFFFFF'), 21);
  assert.equal(contrastRatio('#FFFFFF', '#000000'), 21, 'order does not matter');
  assert.equal(contrastRatio('#777777', '#777777'), 1);
  // #767676 on white is the well-known smallest grey that passes AA for text.
  assert.ok(contrastRatio('#767676', '#FFFFFF') >= 4.5);
  assert.ok(contrastRatio('#777777', '#FFFFFF') < 4.5);
  assert.ok(Math.abs(relativeLuminance('#808080') - 0.2158605) < 1e-6, 'low-channel branch');
});

test('contrast helpers reject colours that are not #RRGGBB', () => {
  for (const bad of ['', 'red', '#FFF', '#GGGGGG', 'FFFFFF', 'rgba(0,0,0,1)']) {
    assert.throws(() => relativeLuminance(bad), /Expected a #RRGGBB colour/);
  }
});

test('every colour pairing used by components meets its WCAG AA minimum', () => {
  const failures = contrastPairs
    .map((p) => ({ ...p, ratio: contrastRatio(p.foreground, p.background) }))
    .filter((p) => p.ratio < contrastMinimum[p.use])
    .map((p) => `${p.name}: ${p.ratio.toFixed(2)} < ${contrastMinimum[p.use]}`);
  assert.deepEqual(failures, []);
});

test('every tone is covered by a tested contrast pair', () => {
  for (const [name, t] of Object.entries(tone)) {
    assert.ok(
      contrastPairs.some((p) => p.foreground === t.foreground && p.background === t.background),
      `${name} tone has no contrast pair`,
    );
  }
});

test('V3 puts ink, not white, on tangerine: white would fail AA', () => {
  assert.equal(tone.you.foreground, palette.ink);
  assert.ok(contrastRatio(palette.white, palette.tangerine) < contrastMinimum.text);
  assert.ok(contrastRatio(palette.ink, palette.tangerine) >= contrastMinimum.text);
});

test('brand tangerine is preserved; controls use the accessible variant, which meets 3:1 everywhere', () => {
  assert.equal(palette.tangerine, '#FF6A3D');
  assert.equal(color.you, palette.tangerine);
  // Why the variant exists: the brand fill alone is below 3:1 on white and on the Spark card.
  assert.ok(contrastRatio(palette.tangerine, palette.white) < contrastMinimum.ui);
  assert.ok(contrastRatio(palette.tangerine, palette.lilacMist) < contrastMinimum.ui);
  for (const surface of [palette.white, palette.paper, palette.sand, palette.lilacMist]) {
    assert.ok(contrastRatio(color.interactive, surface) >= contrastMinimum.ui, surface);
  }
  assert.ok(contrastRatio(palette.white, color.interactive) >= contrastMinimum.ui);
});

test('type scale: V3 weights, Arabic family for every weight, readable minimum size', () => {
  assert.deepEqual(typography.weight, { message: 400, note: 500, label: 700, display: 800 });
  for (const [variant, spec] of Object.entries(typography.scale)) {
    assert.ok(spec.size >= 12, `${variant} is at least 12 dp`);
    assert.ok(spec.lineHeight >= spec.size, `${variant} line height fits its size`);
    assert.ok(spec.weight in typography.families.latin, `${variant} has a Latin family`);
    assert.ok(spec.weight in typography.families.arabic, `${variant} has an Arabic family`);
  }
  assert.equal(typography.scale.body.weight, 400, 'messages are light');
  assert.equal(typography.scale.note.weight, 500, 'notes are 500');
  assert.ok(typography.arabicLineHeightScale > 1);
});

test('Latin headings use the display family at 800; text and Arabic keep their families', () => {
  assert.deepEqual([...typography.displayVariants], ['display', 'title', 'headline']);
  for (const variant of typography.displayVariants)
    assert.equal(typography.scale[variant].weight, 800, `${variant} is 800, the only display cut loaded`);
  assert.equal(typography.families.display[800], 'BricolageGrotesque_800ExtraBold');
  assert.equal(typography.displayFontFamily, 'Bricolage Grotesque');
  assert.ok(!('display' in typography.scale.body), 'body text is never the display family');
});

test('touch targets are at least 48 dp; chips reach it with hit slop', () => {
  assert.equal(size.touchTarget, 48);
  for (const key of ['control', 'controlLarge', 'bubbleOption'] as const) {
    assert.ok(size[key] >= size.touchTarget, key);
  }
  assert.ok(size.chip < size.touchTarget && size.chip + 2 * space.xs >= size.touchTarget);
});

test('motion durations are short and ordered; elevation grows', () => {
  const d = motion.duration;
  assert.ok(d.instant < d.fast && d.fast < d.base && d.base < d.slow && d.slow <= 400);
  for (const curve of Object.values(motion.easing)) assert.equal(curve.length, 4);
  assert.ok(elevation.none.elevation < elevation.raised.elevation);
  assert.ok(elevation.raised.elevation < elevation.overlay.elevation);
  assert.ok(
    elevation.card.shadowOpacity < elevation.raised.shadowOpacity,
    'cards lift less than raised layers',
  );
});

test('motion refinements: springs settle, press feedback is subtle, drift is small and slow', () => {
  for (const spring of Object.values(motion.spring)) {
    // Damping ratio ζ = c / (2√(km)); ≥ 0.6 keeps overshoot barely visible.
    const ratio = spring.damping / (2 * Math.sqrt(spring.stiffness * spring.mass));
    assert.ok(ratio >= 0.6, `damping ratio ${ratio.toFixed(2)}`);
  }
  assert.ok(motion.pressScale >= 0.95 && motion.pressScale < 1);
  assert.ok(motion.drift.distance <= 8 && motion.drift.duration >= 3000);
  assert.ok(motion.stagger <= motion.duration.base);
});

test('tints keep the brand colours as the identity: lighter than the brand, readable with ink', () => {
  for (const [tint, brand] of [
    [palette.tangerineTint, palette.tangerine],
    [palette.tealTint, palette.deepTeal],
    [palette.sunTint, palette.sun],
  ] as const) {
    assert.ok(relativeLuminance(tint) > relativeLuminance(brand));
    assert.ok(contrastRatio(palette.ink, tint) >= contrastMinimum.text);
  }
  assert.equal(color.disabledSurface, palette.sand);
});

test('reading text has a 1.5 line height', () => {
  assert.equal(typography.scale.body.lineHeight / typography.scale.body.size, 1.5);
});
