/**
 * Heloyu design tokens — source: Doc/Heloyu — Design V3.pdf ("Show more. Say less.").
 * Platform-neutral plain values, consumed by the Expo app and the Next.js admin.
 */

/** V3 palette. "Colour = a person": each hue carries a fixed meaning. */
export const palette = {
  tangerine: '#FF6A3D',
  deepTeal: '#0B5D57',
  sun: '#FFC93C',
  lilac: '#B7A8FF',
  ink: '#15161A',
  paper: '#FFF7EC',
} as const;

/** Semantic roles from V3. Lilac is reserved for AI: always marked, optional, only for you. */
export const color = {
  you: palette.tangerine,
  partner: palette.deepTeal,
  highlight: palette.sun,
  ai: palette.lilac,
  text: palette.ink,
  background: palette.paper,
} as const;

/** V3 type: Figtree. Light to talk and read, bold to call. */
export const typography = {
  fontFamily: 'Figtree',
  weight: {
    message: 400,
    note: 500,
    label: 700,
  },
} as const;

/** 4-point spacing scale. */
export const space = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 32,
} as const;

/** People are bubbles, so circles are first-class. */
export const radius = {
  sm: 8,
  md: 16,
  lg: 24,
  full: 9999,
} as const;

export const tokens = { palette, color, typography, space, radius } as const;
export type Tokens = typeof tokens;

/** CSS custom properties for web consumers (admin), e.g. `--hy-color-you`. */
export function cssVariables(): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const [name, value] of Object.entries(color)) vars[`--hy-color-${toKebabCase(name)}`] = value;
  for (const [name, value] of Object.entries(space)) vars[`--hy-space-${name}`] = `${value}px`;
  for (const [name, value] of Object.entries(radius)) vars[`--hy-radius-${name}`] = `${value}px`;
  vars['--hy-font-family'] = `${typography.fontFamily}, system-ui, sans-serif`;
  return vars;
}

/** `deepTeal` → `deep-teal`, for CSS custom property names. */
export function toKebabCase(value: string): string {
  return value.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);
}
