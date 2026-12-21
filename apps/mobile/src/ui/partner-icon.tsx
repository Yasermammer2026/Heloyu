import Svg, { Circle } from 'react-native-svg';

import type { IconProps } from './icon-types';

/** Two rings in the 24 × 24 icon grid shared with lucide, overlapping like two people meeting. */
export const PARTNER_RING_RADIUS = 6;
export const PARTNER_RINGS = [
  { cx: 8.5, cy: 12 },
  { cx: 15.5, cy: 12 },
] as const;

/**
 * Custom icon for one-to-one "Partner" practice: two overlapping rings, the pair counterpart of the
 * five-ring Circle icon (refinement approved 2026-12-19; replaces the infinity sign, which read as "forever").
 * Same props and stroke style as the lucide icons. Symmetric, so it needs no mirroring in Arabic.
 */
export function PartnerRings({ color = 'currentColor', size = 24, strokeWidth = 2, testID }: IconProps) {
  return (
    <Svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke={color}
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      testID={testID}>
      {PARTNER_RINGS.map(({ cx, cy }) => (
        <Circle key={cx} cx={cx} cy={cy} r={PARTNER_RING_RADIUS} />
      ))}
    </Svg>
  );
}
