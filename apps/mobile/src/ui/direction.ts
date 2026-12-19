import { I18nManager, type TextStyle } from 'react-native';

import type { TextDirection } from './script';

/** Whether the app is laid out right-to-left (Arabic). */
export function isRTL(): boolean {
  return I18nManager.isRTL;
}

/**
 * `textAlign` value that puts text on the given physical side. React Native swaps left and right in
 * RTL layouts (unless swapping is turned off), so the value depends on the layout direction.
 */
export function alignForDirection(direction: TextDirection): TextStyle['textAlign'] {
  const physical = direction === 'rtl' ? 'right' : 'left';
  if (!I18nManager.isRTL || !I18nManager.doLeftAndRightSwapInRTL) return physical;
  return physical === 'left' ? 'right' : 'left';
}

/** Flips direction-bearing icons (chevrons, back arrows) in RTL. */
export function mirrorStyle() {
  return I18nManager.isRTL ? { transform: [{ scaleX: -1 }] } : undefined;
}
