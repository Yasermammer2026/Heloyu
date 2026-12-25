/**
 * Heloyu design tokens — source: Doc/Heloyu — Design V3.pdf ("Show more. Say less.").
 * Platform-neutral plain values, consumed by the Expo app and the Next.js admin.
 *
 * The six core hues are printed in V3 p. 1. The supporting neutrals and accents below were measured
 * from the V3 screens (pp. 2, 5–7, 27); each comment names where it appears.
 */

/** V3 palette. "Colour = a person": each hue carries a fixed meaning. */
export const palette = {
  tangerine: '#FF6A3D',
  deepTeal: '#0B5D57',
  sun: '#FFC93C',
  lilac: '#B7A8FF',
  ink: '#15161A',
  paper: '#FFF7EC',
  /** Cards, chips, list groups (pp. 6, 27). */
  white: '#FFFFFF',
  /** Segmented track, "Hidden" pill, state backdrops (pp. 2, 6, 27). */
  sand: '#F1E8D9',
  /** Card and chip outlines, upcoming progress dots (pp. 4, 6, 27). */
  line: '#E5DCCD',
  /** V3's switch-off grey; now used for the "Optional" note on ink question bubbles (p. 5). */
  pebble: '#D8CFBE',
  /**
   * Accessible control outline (not a V3 colour; refinement approved 2026-12-19): V3's pebble mixed 61 %
   * toward stone, the lightest warm grey that reaches 3:1 on every surface controls sit on (white, paper,
   * sand, lilac mist). Used for unselected chip, field and bubble-option outlines and the switch track when
   * off, where V3's hairline (#E5DCCD, 1.1-1.4:1) and pebble (#D8CFBE, 1.3-1.6:1) were too faint to find
   * the control. Decorative card outlines and dividers keep `line`.
   */
  taupe: '#89857A',
  /** Secondary text: field labels, section labels, values (pp. 2, 5, 27). */
  stone: '#57554F',
  /** Destructive text, e.g. "Delete account" (p. 27). */
  brick: '#9E2214',
  /** Spark card background (p. 7). */
  lilacMist: '#EFEAFF',
  /** Text on lilac surfaces (p. 7). */
  dusk: '#554F73',
  /** University badge (p. 27). */
  violet: '#5B4AB0',
  /** Interest chip accent (p. 6, "Books"). */
  sky: '#7DC6F1',
  /** Pill on a tangerine header, e.g. "Only matches see this" (p. 27). */
  peach: '#FFBFA6',
  /**
   * Accessible interactive variant of tangerine (not a V3 colour): the brand tangerine shaded 15 % toward
   * ink, so a control that must stand out on its own reaches 3:1 on every surface it sits on (white,
   * paper, sand, lilac mist). Tangerine itself stays the brand colour for fills that carry ink text.
   */
  tangerineStrong: '#DC5D38',
  /**
   * Quiet tints of the brand colours (UI refinement 2026-12, not V3 colours): soft backgrounds for icon
   * marks, status chips and hub cards, so a screen can carry one accent without flooding it. Each holds
   * ink and its own brand colour's strong text at AA (tested below).
   */
  tangerineTint: '#FFE5DA',
  tealTint: '#DCEDEA',
  sunTint: '#FFF0C2',
} as const;

export type PaletteName = keyof typeof palette;

/** Semantic roles. Lilac is reserved for AI: always marked, optional, only for you. */
export const color = {
  you: palette.tangerine,
  partner: palette.deepTeal,
  highlight: palette.sun,
  ai: palette.lilac,
  text: palette.ink,
  background: palette.paper,
  surface: palette.white,
  surfaceMuted: palette.sand,
  aiSurface: palette.lilacMist,
  border: palette.line,
  textMuted: palette.stone,
  textOnAi: palette.dusk,
  textInverse: palette.paper,
  /** Labels and icons of the places not selected on the ink navigation bar (Phase 4). */
  navInactive: palette.taupe,
  danger: palette.brick,
  university: palette.violet,
  /** Controls whose on-state colour must meet 3:1 by itself, e.g. the switch track when on. */
  interactive: palette.tangerineStrong,
  switchOff: palette.taupe,
  /** Outline of unselected interactive controls (chips, fields, bubble options): 3:1 on every surface. */
  controlBorder: palette.taupe,
  focus: palette.deepTeal,
  overlay: 'rgba(21, 22, 26, 0.48)',
  /** Tinted surfaces: one per brand role (refinement 2026-12). */
  youSurface: palette.tangerineTint,
  partnerSurface: palette.tealTint,
  highlightSurface: palette.sunTint,
  /** Disabled buttons keep their shape on sand with readable stone text, instead of fading to 40 %. */
  disabledSurface: palette.sand,
  disabledText: palette.stone,
} as const;

export type ColorName = keyof typeof color;

/**
 * Tones used by chips, cards, buttons and avatars: background plus the text colour that passes WCAG AA
 * on it. V3 puts ink (not white) on tangerine and sun.
 */
export const tone = {
  ink: { background: palette.ink, foreground: palette.paper },
  you: { background: palette.tangerine, foreground: palette.ink },
  partner: { background: palette.deepTeal, foreground: palette.white },
  sun: { background: palette.sun, foreground: palette.ink },
  ai: { background: palette.lilac, foreground: palette.ink },
  aiSoft: { background: palette.lilacMist, foreground: palette.ink },
  sky: { background: palette.sky, foreground: palette.ink },
  /** A fifth person colour, for circles of five (Phase 4). */
  peach: { background: palette.peach, foreground: palette.ink },
  university: { background: palette.violet, foreground: palette.white },
  surface: { background: palette.white, foreground: palette.ink },
  muted: { background: palette.sand, foreground: palette.stone },
  danger: { background: palette.brick, foreground: palette.white },
} as const;

export type ToneName = keyof typeof tone;

/**
 * Colour is a person (V3 p. 1): tangerine is me, teal my partner. Other people in a circle take these in
 * order, by their seat. Lilac is never a person: it means AI.
 */
export const personTones = ['partner', 'sun', 'sky', 'peach'] as const satisfies readonly ToneName[];
export type PersonTone = 'you' | (typeof personTones)[number];

/**
 * V3 type: Figtree for Latin, "Light to talk and read. 400 for messages, 500 for notes, 700+ only for
 * labels." Arabic uses IBM Plex Sans Arabic (open licence, chosen to sit beside Figtree; swappable).
 * V3's large headings are set in a grotesque with more character than Figtree: Latin display, title and
 * headline at 800 use Bricolage Grotesque ExtraBold (open licence, Phase 4 decision; ADR 0009).
 * Family names match the files loaded by the app (`@expo-google-fonts/*`).
 */
export const typography = {
  fontFamily: 'Figtree',
  displayFontFamily: 'Bricolage Grotesque',
  arabicFontFamily: 'IBM Plex Sans Arabic',
  weight: {
    message: 400,
    note: 500,
    label: 700,
    display: 800,
  },
  families: {
    latin: {
      400: 'Figtree_400Regular',
      500: 'Figtree_500Medium',
      700: 'Figtree_700Bold',
      800: 'Figtree_800ExtraBold',
    },
    arabic: {
      400: 'IBMPlexSansArabic_400Regular',
      500: 'IBMPlexSansArabic_500Medium',
      700: 'IBMPlexSansArabic_700Bold',
      // The Arabic family stops at 700; display text uses its boldest cut.
      800: 'IBMPlexSansArabic_700Bold',
    },
    /** Latin headings (display, title, headline) at 800. Arabic headings keep IBM Plex Sans Arabic. */
    display: {
      800: 'BricolageGrotesque_800ExtraBold',
    },
  },
  /** The type variants set in the display family when Latin and at 800. */
  displayVariants: ['display', 'title', 'headline'],
  /** Arabic glyphs need taller lines than Latin at the same size. */
  arabicDisplayLineHeightScale: 1.45,
  arabicLineHeightScale: 1.25,
  /** Sizes and line heights in dp (V3 phone frames are 390 dp wide). */
  scale: {
    display: { size: 36, lineHeight: 40, weight: 800, letterSpacing: -0.5 },
    title: { size: 28, lineHeight: 34, weight: 800, letterSpacing: -0.3 },
    headline: { size: 22, lineHeight: 28, weight: 800, letterSpacing: 0 },
    // 1.5 for reading text (refinement 2026-12; was 22): calmer paragraphs, matches WCAG 1.4.12 guidance.
    body: { size: 16, lineHeight: 24, weight: 400, letterSpacing: 0 },
    bodyStrong: { size: 16, lineHeight: 22, weight: 700, letterSpacing: 0 },
    label: { size: 15, lineHeight: 20, weight: 700, letterSpacing: 0 },
    note: { size: 14, lineHeight: 20, weight: 500, letterSpacing: 0 },
    overline: { size: 12, lineHeight: 16, weight: 700, letterSpacing: 1.6 },
  },
} as const;

export type FontWeight = keyof typeof typography.families.latin;
export type TypeVariant = keyof typeof typography.scale;

/** 4-point spacing scale. */
export const space = {
  xxs: 2,
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 32,
  xxl: 48,
} as const;

/** People are bubbles, so circles are first-class. */
export const radius = {
  sm: 8,
  md: 16,
  lg: 24,
  /** Speech-bubble corner: three corners use `bubble`, the tail corner uses `tail`. */
  bubble: 22,
  tail: 6,
  full: 9999,
} as const;

/** Component sizes in dp. */
export const size = {
  /** Minimum touch target (WCAG 2.5.5 / Android guidance): 48 × 48 dp. */
  touchTarget: 48,
  control: 48,
  controlLarge: 56,
  /** Chips are 40 dp tall in V3; hit slop brings their touch area to 48. */
  chip: 40,
  icon: 20,
  iconLarge: 24,
  avatar: 56,
  avatarLarge: 96,
  switchWidth: 52,
  switchHeight: 32,
  checkbox: 28,
  bubbleOption: 64,
} as const;

/** V3 is mostly flat; elevation is for floating layers only. */
export const elevation = {
  none: { shadowColor: palette.ink, shadowOpacity: 0, shadowRadius: 0, shadowOffsetY: 0, elevation: 0 },
  /** Soft, warm lift for hub cards on paper (refinement 2026-12). */
  card: { shadowColor: palette.ink, shadowOpacity: 0.06, shadowRadius: 12, shadowOffsetY: 4, elevation: 1 },
  raised: { shadowColor: palette.ink, shadowOpacity: 0.08, shadowRadius: 8, shadowOffsetY: 2, elevation: 2 },
  overlay: {
    shadowColor: palette.ink,
    shadowOpacity: 0.16,
    shadowRadius: 24,
    shadowOffsetY: 8,
    elevation: 8,
  },
} as const;

/** Durations in ms; easing as cubic-bezier control points. Respect the OS "reduce motion" setting. */
export const motion = {
  duration: { instant: 0, fast: 120, base: 200, slow: 320 },
  easing: {
    standard: [0.2, 0, 0, 1],
    enter: [0, 0, 0, 1],
    exit: [0.3, 0, 1, 1],
  },
  /**
   * Springs for things a person moves (press, switch, segmented thumb, sheets): settle quickly, no
   * bounce worth noticing. Reanimated `withSpring` config (damping, stiffness, mass).
   */
  spring: {
    snappy: { damping: 26, stiffness: 420, mass: 0.7 },
    gentle: { damping: 22, stiffness: 220, mass: 1 },
  },
  /** Press feedback: buttons and chips shrink this much while held. */
  pressScale: 0.97,
  /** Ambient drift of decorative bubbles (welcome): small, slow, and off under reduce motion. */
  drift: { distance: 5, duration: 4200 },
  /** Stagger between items arriving together (bubbles, list sections). */
  stagger: 70,
} as const;

export const tokens = {
  palette,
  color,
  tone,
  personTones,
  typography,
  space,
  radius,
  size,
  elevation,
  motion,
} as const;
export type Tokens = typeof tokens;

/** CSS custom properties for web consumers (admin), e.g. `--hy-color-you`. */
export function cssVariables(): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const [name, value] of Object.entries(color)) vars[`--hy-color-${toKebabCase(name)}`] = value;
  for (const [name, value] of Object.entries(space)) vars[`--hy-space-${name}`] = `${value}px`;
  for (const [name, value] of Object.entries(radius)) vars[`--hy-radius-${name}`] = `${value}px`;
  // Latin glyphs from Figtree, Arabic glyphs from the Arabic family (browsers fall back per character).
  vars['--hy-font-family'] =
    `${typography.fontFamily}, '${typography.arabicFontFamily}', system-ui, sans-serif`;
  return vars;
}

/** `deepTeal` → `deep-teal`, for CSS custom property names. */
export function toKebabCase(value: string): string {
  return value.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);
}

// ---------------------------------------------------------------------------------------------------
// Contrast (WCAG 2.2)

/** Relative luminance of a `#RRGGBB` colour. */
export function relativeLuminance(hex: string): number {
  const match = /^#([0-9a-f]{6})$/i.exec(hex);
  if (!match?.[1]) throw new Error(`Expected a #RRGGBB colour, got ${hex}`);
  const value = Number.parseInt(match[1], 16);
  const channels = [(value >> 16) & 0xff, (value >> 8) & 0xff, value & 0xff].map((c) => {
    const s = c / 255;
    return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

/** WCAG contrast ratio between two `#RRGGBB` colours, from 1 to 21. */
export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [relativeLuminance(a), relativeLuminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

/** Minimum ratios: 4.5 for body text, 3 for large text (≥ 18.66 dp bold / 24 dp) and UI parts. */
export const contrastMinimum = { text: 4.5, largeText: 3, ui: 3 } as const;

export type ContrastPair = {
  name: string;
  foreground: string;
  background: string;
  use: keyof typeof contrastMinimum;
};

/**
 * Every text/background and UI pairing the components use. The token tests assert each meets its
 * minimum, so a colour change that breaks accessibility fails CI.
 */
export const contrastPairs: readonly ContrastPair[] = [
  { name: 'ink on paper', foreground: palette.ink, background: palette.paper, use: 'text' },
  { name: 'ink on white', foreground: palette.ink, background: palette.white, use: 'text' },
  { name: 'ink on sand', foreground: palette.ink, background: palette.sand, use: 'text' },
  { name: 'stone on paper', foreground: palette.stone, background: palette.paper, use: 'text' },
  { name: 'stone on white', foreground: palette.stone, background: palette.white, use: 'text' },
  { name: 'stone on sand', foreground: palette.stone, background: palette.sand, use: 'text' },
  { name: 'brick on white', foreground: palette.brick, background: palette.white, use: 'text' },
  { name: 'brick on paper', foreground: palette.brick, background: palette.paper, use: 'text' },
  { name: 'dusk on lilac mist', foreground: palette.dusk, background: palette.lilacMist, use: 'text' },
  { name: 'deep teal on paper', foreground: palette.deepTeal, background: palette.paper, use: 'text' },
  // Phase 4: the ink navigation bar, the peach person colour, the "Test" label.
  { name: 'paper on ink', foreground: palette.paper, background: palette.ink, use: 'text' },
  {
    name: 'taupe on ink (nav, not selected)',
    foreground: palette.taupe,
    background: palette.ink,
    use: 'text',
  },
  { name: 'ink on peach', foreground: palette.ink, background: palette.peach, use: 'text' },
  { name: 'ink on sky', foreground: palette.ink, background: palette.sky, use: 'text' },
  { name: 'ink on sun', foreground: palette.ink, background: palette.sun, use: 'text' },
  { name: 'white on deep teal', foreground: palette.white, background: palette.deepTeal, use: 'text' },
  // Tints (refinement 2026-12): ink text, the matching strong colour, and muted text on each.
  ...(['tangerineTint', 'tealTint', 'sunTint'] as const).flatMap((tint) => [
    { name: `ink on ${tint}`, foreground: palette.ink, background: palette[tint], use: 'text' as const },
    { name: `stone on ${tint}`, foreground: palette.stone, background: palette[tint], use: 'text' as const },
  ]),
  { name: 'deep teal on teal tint', foreground: palette.deepTeal, background: palette.tealTint, use: 'text' },
  {
    name: 'disabled text on disabled surface',
    foreground: color.disabledText,
    background: color.disabledSurface,
    use: 'text',
  },
  ...Object.entries(tone).map(([name, t]) => ({
    name: `${name} tone`,
    foreground: t.foreground,
    background: t.background,
    use: 'text' as const,
  })),
  { name: 'focus ring on paper', foreground: color.focus, background: palette.paper, use: 'ui' },
  { name: 'focus ring on white', foreground: color.focus, background: palette.white, use: 'ui' },
  { name: 'ink control on paper', foreground: palette.ink, background: palette.paper, use: 'ui' },
  // Switch on: the track against every surface a switch sits on, and the white thumb against the track.
  ...(['white', 'paper', 'sand', 'lilacMist'] as const).map((surface) => ({
    name: `interactive on ${surface}`,
    foreground: color.interactive,
    background: palette[surface],
    use: 'ui' as const,
  })),
  // Unselected controls and the switch when off: the outline/track must be findable on every surface.
  ...(['white', 'paper', 'sand', 'lilacMist'] as const).map((surface) => ({
    name: `control outline on ${surface}`,
    foreground: color.controlBorder,
    background: palette[surface],
    use: 'ui' as const,
  })),
  { name: 'switch thumb on switch off', foreground: palette.white, background: color.switchOff, use: 'ui' },
  {
    name: 'switch thumb on interactive',
    foreground: palette.white,
    background: color.interactive,
    use: 'ui',
  },
];
