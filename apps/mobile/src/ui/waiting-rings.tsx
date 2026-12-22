import { color } from '@heloyu/design-tokens';
import { useEffect, useState, type ReactNode } from 'react';
import { Animated, Easing, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { useMotionAllowed } from './use-reduced-motion';

export type WaitingRingsProps = {
  /** What sits in the centre, usually the person's own bubble. */
  children: ReactNode;
  /** Breathing while looking; at rest while paused, offline or nobody fits. */
  active?: boolean;
  /** Outer diameter in dp. */
  size?: number;
  style?: StyleProp<ViewStyle>;
  testID?: string;
};

/** One full breath, in and out (brief 5.3.5: about four seconds). */
export const BREATH_MS = 4000;
const RINGS = [1, 0.74, 0.5] as const;

/**
 * Soft tangerine rings around the person (V3 p. 10, simplified): no dots pretending to be people, no timer.
 * They breathe slowly while looking, one moving thing on the screen, and hold still with "reduce motion".
 */
export function WaitingRings({ children, active = true, size = 280, style, testID }: WaitingRingsProps) {
  const breathing = useMotionAllowed() && active;
  const [breath] = useState(() => new Animated.Value(0));

  useEffect(() => {
    if (!breathing) {
      breath.setValue(0);
      return;
    }
    const half = BREATH_MS / 2;
    const easing = Easing.inOut(Easing.sin);
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(breath, { toValue: 1, duration: half, easing, useNativeDriver: true }),
        Animated.timing(breath, { toValue: 0, duration: half, easing, useNativeDriver: true }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [breathing, breath]);

  return (
    <View
      testID={testID}
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
      style={[styles.frame, { width: size, height: size }, style]}>
      {RINGS.map((share, index) => {
        const diameter = size * share;
        // Outer rings move a little more than inner ones, so the breath reads as soft depth.
        const scale = breath.interpolate({
          inputRange: [0, 1],
          outputRange: [1, 1 + 0.05 * (RINGS.length - index)],
        });
        return (
          <Animated.View
            key={share}
            testID={testID ? `${testID}-ring-${index}` : undefined}
            style={[
              styles.ring,
              {
                width: diameter,
                height: diameter,
                borderRadius: diameter / 2,
                opacity: [0.45, 0.7, 1][index],
                transform: [{ scale }],
              },
            ]}
          />
        );
      })}
      <View style={styles.centre}>{children}</View>
    </View>
  );
}

const styles = StyleSheet.create({
  frame: { alignItems: 'center', justifyContent: 'center', alignSelf: 'center' },
  ring: { position: 'absolute', backgroundColor: color.youSurface },
  centre: { alignItems: 'center', justifyContent: 'center' },
});
