import { motion } from '@heloyu/design-tokens';
import { useState } from 'react';
import { Animated, Pressable } from 'react-native';

import { useReducedMotion } from './use-reduced-motion';

/** A Pressable whose style can hold Animated values (the press scale). */
export const AnimatedPressable = Animated.createAnimatedComponent(Pressable);

/**
 * Press feedback for buttons, chips and options: the control eases to `motion.pressScale` while held and
 * springs back on release, on the native thread. Under the OS "reduce motion" setting it stays still.
 */
export function usePressFeedback(enabled = true) {
  const reducedMotion = useReducedMotion();
  const [scale] = useState(() => new Animated.Value(1));
  const active = enabled && !reducedMotion;
  const to = (value: number) => {
    if (!active) return;
    Animated.spring(scale, {
      toValue: value,
      useNativeDriver: true,
      damping: motion.spring.snappy.damping,
      stiffness: motion.spring.snappy.stiffness,
      mass: motion.spring.snappy.mass,
    }).start();
  };
  return {
    style: { transform: [{ scale }] },
    onPressIn: () => to(motion.pressScale),
    onPressOut: () => to(1),
    /** True when the feedback animates (for tests and callers that adjust other cues). */
    animated: active,
  };
}
