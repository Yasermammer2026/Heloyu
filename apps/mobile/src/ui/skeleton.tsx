import { color, motion, radius as radii } from '@heloyu/design-tokens';
import { useEffect, useState } from 'react';
import { Animated, type DimensionValue } from 'react-native';

import { useReducedMotion } from './use-reduced-motion';

export type SkeletonProps = {
  width?: DimensionValue;
  height: number;
  radius?: number;
  testID?: string;
};

/**
 * A placeholder block in the shape of what is loading, so the layout doesn't jump when it arrives.
 * It breathes gently (opacity on the native thread) and holds still under reduce motion. Screen readers
 * hear the surrounding "loading" state, not each block.
 */
export function Skeleton({ width = '100%', height, radius = radii.sm, testID }: SkeletonProps) {
  const reducedMotion = useReducedMotion();
  const [pulse] = useState(() => new Animated.Value(0));
  useEffect(() => {
    if (reducedMotion) return;
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 1, duration: motion.duration.slow * 2, useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 0, duration: motion.duration.slow * 2, useNativeDriver: true }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [pulse, reducedMotion]);
  return (
    <Animated.View
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
      testID={testID}
      style={{
        width,
        height,
        borderRadius: radius,
        backgroundColor: color.surfaceMuted,
        opacity: pulse.interpolate({ inputRange: [0, 1], outputRange: [1, 0.55] }),
      }}
    />
  );
}
