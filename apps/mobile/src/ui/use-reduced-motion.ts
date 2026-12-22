import { useEffect, useState } from 'react';
import { AccessibilityInfo } from 'react-native';

/** The OS "reduce motion" setting: null until the first answer arrives. */
export function useReduceMotionSetting(): boolean | null {
  const [reduced, setReduced] = useState<boolean | null>(null);
  useEffect(() => {
    let active = true;
    void AccessibilityInfo.isReduceMotionEnabled().then((value) => {
      if (active) setReduced(value);
    });
    const subscription = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduced);
    return () => {
      active = false;
      subscription.remove();
    };
  }, []);
  return reduced;
}

/** True when the OS asks for reduced motion; animations then jump to their end state. */
export function useReducedMotion(): boolean {
  return useReduceMotionSetting() ?? false;
}

/**
 * True only once the OS has said motion is fine. For animations that play on their own (an entrance, a
 * breathing loop) rather than in answer to a touch: they wait for the answer, so someone who asked for
 * reduced motion never sees them start.
 */
export function useMotionAllowed(): boolean {
  return useReduceMotionSetting() === false;
}
