import { motion, type PersonTone } from '@heloyu/design-tokens';
import { useEffect, useRef, useState } from 'react';
import { Animated, I18nManager, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { PersonBubble } from './person-bubble';
import { useReduceMotionSetting } from './use-reduced-motion';

export type PairPerson = { name: string; imageUri?: string; tone?: PersonTone; test?: boolean };

export type PairHeroProps = {
  me: PairPerson;
  them: PairPerson;
  size?: number;
  /**
   * `arrive`: the bubbles come in from each side and settle, once (the introduction, brief 5.3.6).
   * `together`: they start apart and meet (the "It's a yes" moment, 5.3.7). `none`: still.
   */
  entrance?: 'arrive' | 'together' | 'none';
  /** Called once the entrance has settled (immediately when still), so following content can follow. */
  onSettled?: () => void;
  style?: StyleProp<ViewStyle>;
  testID?: string;
};

/** How far the bubbles overlap, as a share of their size. */
const OVERLAP = 0.18;

/**
 * Two people as two equal bubbles, slightly overlapping: me (tangerine) at the start edge, them at the end.
 * The row mirrors in Arabic; entrances move from the matching sides. Only position, scale and opacity move,
 * on the native driver; with "reduce motion" everything is in place at once.
 */
export function PairHero({
  me,
  them,
  size = 128,
  entrance = 'none',
  onSettled,
  style,
  testID,
}: PairHeroProps) {
  const reduced = useReduceMotionSetting();
  const wanted = entrance !== 'none';
  // Until the OS answers, an entrance waits at its start, so reduced-motion users never see it begin.
  const phase = !wanted || reduced === true ? 'still' : reduced === null ? 'waiting' : 'play';
  const [progress] = useState(() => new Animated.Value(wanted ? 0 : 1));
  const settled = useRef(false);

  useEffect(() => {
    if (phase === 'waiting' || settled.current) return;
    if (phase === 'still') {
      settled.current = true;
      progress.setValue(1);
      onSettled?.();
      return;
    }
    const total = 700 - motion.duration.slow; // leave the last part of 700 ms for what follows
    const animation = Animated.spring(progress, {
      toValue: 1,
      useNativeDriver: true,
      damping: motion.spring.gentle.damping,
      stiffness: motion.spring.gentle.stiffness,
      mass: motion.spring.gentle.mass,
      restSpeedThreshold: 0.01,
      restDisplacementThreshold: 0.01,
    });
    const timer = setTimeout(() => {
      settled.current = true;
      onSettled?.();
    }, total);
    animation.start();
    return () => {
      clearTimeout(timer);
      animation.stop();
    };
    // The entrance plays once per mount; a later onSettled identity must not replay it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase]);

  // Physical offsets: the start side is left in English and right in Arabic.
  const startSign = I18nManager.isRTL ? 1 : -1;
  const distance = entrance === 'together' ? size * 0.35 : size * 0.6;
  const offset = (sign: number) =>
    progress.interpolate({ inputRange: [0, 1], outputRange: [sign * distance, 0] });
  const opacity =
    entrance === 'together' ? 1 : progress.interpolate({ inputRange: [0, 0.6, 1], outputRange: [0, 1, 1] });
  return (
    <View testID={testID} style={[styles.row, { height: size }, style]}>
      <Animated.View style={{ opacity, transform: [{ translateX: offset(startSign) }] }}>
        <PersonBubble
          name={me.name}
          imageUri={me.imageUri}
          tone={me.tone ?? 'you'}
          size={size}
          tail="bottomEnd"
          testID={testID ? `${testID}-me` : undefined}
        />
      </Animated.View>
      <Animated.View
        style={{
          marginStart: -size * OVERLAP,
          opacity,
          transform: [{ translateX: offset(-startSign) }],
        }}>
        <PersonBubble
          outlined
          name={them.name}
          imageUri={them.imageUri}
          tone={them.tone ?? 'partner'}
          size={size}
          tail="bottomStart"
          test={them.test}
          testID={testID ? `${testID}-them` : undefined}
        />
      </Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center' },
});
