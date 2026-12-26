import { radius, typography, type FontWeight, type TypeVariant } from '@heloyu/design-tokens';
import type { ViewStyle } from 'react-native';

import type { Script } from './script';

const displayVariants: readonly TypeVariant[] = typography.displayVariants;

/**
 * Font family name for a weight and script, as registered by `useAppFonts`. Latin headings (display, title,
 * headline) at 800 use the display family; everything else, and all Arabic, uses the text families.
 */
export function fontFamily(weight: FontWeight, script: Script, variant?: TypeVariant): string {
  if (script !== 'arabic' && weight === 800 && variant && displayVariants.includes(variant))
    return typography.families.display[800];
  return typography.families[script === 'arabic' ? 'arabic' : 'latin'][weight];
}

/** Line height for a type variant; Arabic gets taller lines so diacritics are not clipped. */
export function lineHeight(variant: TypeVariant, script: Script): number {
  const base = typography.scale[variant].lineHeight;
  return script === 'arabic'
    ? Math.round(
        base *
          (displayVariants.includes(variant)
            ? typography.arabicDisplayLineHeightScale
            : typography.arabicLineHeightScale),
      )
    : base;
}

/**
 * Speech-bubble corners (V3 "people are bubbles"): three round corners and a tighter tail corner.
 * Logical corners mirror automatically in Arabic.
 */
export type BubbleTail = 'bottomStart' | 'bottomEnd' | 'none';

export function bubbleCorners(tail: BubbleTail = 'bottomStart', round: number = radius.bubble): ViewStyle {
  return {
    borderTopStartRadius: round,
    borderTopEndRadius: round,
    borderBottomStartRadius: tail === 'bottomStart' ? radius.tail : round,
    borderBottomEndRadius: tail === 'bottomEnd' ? radius.tail : round,
  };
}

/**
 * From this OS text scale up, rows stack their parts instead of squeezing them side by side, so large
 * text wraps between words rather than breaking words or truncating.
 */
export const LARGE_TEXT_SCALE = 1.5;

/** Hit slop that grows a control to the 48 dp minimum touch target. */
export function hitSlopFor(width: number, height: number, target = 48) {
  const vertical = Math.max(0, Math.ceil((target - height) / 2));
  const horizontal = Math.max(0, Math.ceil((target - width) / 2));
  return { top: vertical, bottom: vertical, left: horizontal, right: horizontal };
}
