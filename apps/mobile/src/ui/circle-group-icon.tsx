import Svg, { Circle } from 'react-native-svg';

import type { IconProps } from './icon-types';

/** Ring radius and pentagon geometry in the 24 × 24 icon grid shared with lucide. */
export const CIRCLE_GROUP_RING_RADIUS = 2;
const PENTAGON_RADIUS = 7.6;
const CENTRE = { x: 12, y: 12.4 };

/** Five ring centres on a pentagon, the first at the top: "a circle of people" (V3 p. 6, mode "Circle"). */
export const CIRCLE_GROUP_RINGS = Array.from({ length: 5 }, (_, index) => {
  const angle = ((-90 + index * 72) * Math.PI) / 180;
  return {
    cx: Math.round((CENTRE.x + PENTAGON_RADIUS * Math.cos(angle)) * 100) / 100,
    cy: Math.round((CENTRE.y + PENTAGON_RADIUS * Math.sin(angle)) * 100) / 100,
  };
});

/**
 * Custom icon for small-group "Circle" conversations, drawn like V3's cluster of five rings. Same props and
 * stroke style as the lucide icons, so it can be passed wherever an icon is expected. Decorative: the
 * control that shows it provides the accessible name.
 */
export function CircleGroup({ color = 'currentColor', size = 24, strokeWidth = 2, testID }: IconProps) {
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
      {CIRCLE_GROUP_RINGS.map(({ cx, cy }) => (
        <Circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={CIRCLE_GROUP_RING_RADIUS} />
      ))}
    </Svg>
  );
}
