import { color, typography, type FontWeight, type TypeVariant } from '@heloyu/design-tokens';
import { Children, isValidElement, type ReactNode } from 'react';
import { Text as RNText, type TextProps as RNTextProps, type TextStyle } from 'react-native';

import { alignForDirection, isRTL } from './direction';
import { detectDirection, isolate, splitScriptRuns, type Script } from './script';
import { useTextScale } from './text-scale';
import { fontFamily, lineHeight } from './theme';

export type TextTone = 'default' | 'muted' | 'inverse' | 'danger' | 'you' | 'partner' | 'onAi';

const toneColor: Record<TextTone, string> = {
  default: color.text,
  muted: color.textMuted,
  inverse: color.textInverse,
  danger: color.danger,
  you: color.you,
  partner: color.partner,
  onAi: color.textOnAi,
};

const headerVariants: ReadonlySet<TypeVariant> = new Set(['display', 'title', 'headline']);

export type TextProps = RNTextProps & {
  /** Type scale step from the design tokens. Default `body` (400, for messages and reading). */
  variant?: TypeVariant;
  tone?: TextTone;
  /** Explicit colour, e.g. a tone's foreground; wins over `tone`. */
  color?: string;
  weight?: FontWeight;
  /** Logical alignment: `start` is left in English and right in Arabic. */
  align?: 'start' | 'center' | 'end';
};

/** All children as one string, or null when they include elements. */
function plainText(children: ReactNode): string | null {
  let text = '';
  for (const child of Children.toArray(children)) {
    if (typeof child === 'string' || typeof child === 'number') text += String(child);
    else if (isValidElement(child)) return null;
  }
  return text;
}

/**
 * Design-system text. Picks Figtree or IBM Plex Sans Arabic per run of the text itself (not the UI
 * language), uses taller lines for Arabic and never letter-spaces Arabic (it would break joining).
 * Display, title and headline variants are announced as headings.
 */
export function Text({
  variant = 'body',
  tone = 'default',
  color: colorOverride,
  weight,
  align = 'start',
  style,
  children,
  accessibilityRole,
  ...rest
}: TextProps) {
  const spec = typography.scale[variant];
  const scale = useTextScale((state) => state.scale);
  const resolvedWeight = weight ?? spec.weight;
  const text = plainText(children);
  const runs = text ? splitScriptRuns(text) : [];
  const anyArabic = runs.some((run) => run.script === 'arabic');
  const primary: Script = anyArabic && runs.every((run) => run.script === 'arabic') ? 'arabic' : 'latin';

  const base: TextStyle = {
    fontFamily: fontFamily(resolvedWeight, primary, variant),
    fontSize: spec.size * scale,
    lineHeight: lineHeight(variant, anyArabic ? 'arabic' : 'latin') * scale,
    letterSpacing: anyArabic ? 0 : spec.letterSpacing,
    color: colorOverride ?? toneColor[tone],
    textAlign: align === 'center' ? 'center' : align === 'end' ? 'right' : 'left',
    textTransform: variant === 'overline' ? 'uppercase' : 'none',
  };

  const content =
    runs.length > 1
      ? runs.map((run, index) => (
          <RNText key={index} style={{ fontFamily: fontFamily(resolvedWeight, run.script, variant) }}>
            {run.text}
          </RNText>
        ))
      : children;

  return (
    <RNText
      accessibilityRole={accessibilityRole ?? (headerVariants.has(variant) ? 'header' : undefined)}
      style={[base, style]}
      {...rest}>
      {content}
    </RNText>
  );
}

export type BidiTextProps = Omit<TextProps, 'children' | 'align'> & { text: string };

/**
 * User-supplied text of unknown direction (names, answers, messages): isolated so it cannot reorder
 * the layout around it, and aligned by its own first strong character.
 */
export function BidiText({ text, style, ...rest }: BidiTextProps) {
  const direction = detectDirection(text, isRTL() ? 'rtl' : 'ltr');
  return (
    <Text {...rest} style={[{ textAlign: alignForDirection(direction), writingDirection: direction }, style]}>
      {isolate(text)}
    </Text>
  );
}
