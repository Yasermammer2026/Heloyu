import { color, motion, size } from '@heloyu/design-tokens';
import { useEffect, useState } from 'react';
import { Animated, Pressable, StyleSheet, type PressableProps } from 'react-native';

import { isRTL } from './direction';
import { hitSlopFor } from './theme';
import { useReducedMotion } from './use-reduced-motion';

const THUMB = size.switchHeight - 6;
const TRAVEL = size.switchWidth - THUMB - 6;

export type ToggleProps = Omit<PressableProps, 'children' | 'style' | 'onPress'> & {
  value: boolean;
  onValueChange: (value: boolean) => void;
  /** Required: what the switch controls, for screen readers. */
  accessibilityLabel: string;
};

/**
 * V3 switch: tangerine when on, taupe (an accessible pebble) when off (pp. 7, 27). Mirrors in Arabic. The on track uses the
 * accessible interactive tangerine (3:1 on every surface) rather than the brand fill.
 */
export function Toggle({ value, onValueChange, disabled = false, ...rest }: ToggleProps) {
  const reducedMotion = useReducedMotion();
  const [position] = useState(() => new Animated.Value(value ? 1 : 0));

  useEffect(() => {
    Animated.timing(position, {
      toValue: value ? 1 : 0,
      duration: reducedMotion ? motion.duration.instant : motion.duration.base,
      useNativeDriver: true,
    }).start();
  }, [value, reducedMotion, position]);

  const translateX = position.interpolate({
    inputRange: [0, 1],
    outputRange: [0, isRTL() ? -TRAVEL : TRAVEL],
  });

  return (
    <Pressable
      accessibilityRole="switch"
      accessibilityState={{ checked: value, disabled }}
      disabled={disabled}
      hitSlop={hitSlopFor(size.switchWidth, size.switchHeight)}
      onPress={() => onValueChange(!value)}
      style={[
        styles.track,
        { backgroundColor: value ? color.interactive : color.switchOff },
        disabled && styles.disabled,
      ]}
      {...rest}>
      <Animated.View style={[styles.thumb, { transform: [{ translateX }] }]} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  track: {
    width: size.switchWidth,
    height: size.switchHeight,
    borderRadius: size.switchHeight / 2,
    padding: 3,
    justifyContent: 'center',
  },
  thumb: {
    width: THUMB,
    height: THUMB,
    borderRadius: THUMB / 2,
    backgroundColor: color.surface,
  },
  disabled: { opacity: 0.4 },
});
