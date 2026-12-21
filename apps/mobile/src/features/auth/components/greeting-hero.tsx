import { motion, palette, space } from '@heloyu/design-tokens';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Animated, Easing, StyleSheet, View, type ViewStyle } from 'react-native';

import { Text, useReducedMotion } from '@/ui';
import { bubbleCorners } from '@/ui/theme';

type Greeting = {
  text: string;
  background: string;
  foreground: string;
  size: 'lg' | 'md' | 'sm';
  tail: 'bottomStart' | 'bottomEnd';
  position: ViewStyle;
};

// V3 p. 3: "hello" in many languages as speech bubbles on tangerine. Positions follow the page.
const greetings: Greeting[] = [
  {
    text: '안녕',
    background: palette.white,
    foreground: palette.ink,
    size: 'sm',
    tail: 'bottomStart',
    position: { top: '4%', left: '48%' },
  },
  {
    text: 'hello',
    background: palette.ink,
    foreground: palette.white,
    size: 'lg',
    tail: 'bottomStart',
    position: { top: '17%', left: '7%' },
  },
  {
    text: 'مرحبا',
    background: palette.white,
    foreground: palette.ink,
    size: 'md',
    tail: 'bottomEnd',
    position: { top: '13%', right: '6%' },
  },
  {
    text: '你好',
    background: palette.sun,
    foreground: palette.ink,
    size: 'md',
    tail: 'bottomStart',
    position: { top: '50%', left: '15%' },
  },
  {
    text: 'hola',
    background: palette.deepTeal,
    foreground: palette.white,
    size: 'md',
    tail: 'bottomEnd',
    position: { top: '43%', right: '11%' },
  },
  {
    text: 'salut',
    background: palette.lilac,
    foreground: palette.ink,
    size: 'sm',
    tail: 'bottomStart',
    position: { top: '75%', left: '38%' },
  },
];

// Bubble sizes map to the type scale (display, title, headline), so no sizes are invented here.
const sizes = {
  lg: { variant: 'display', padding: { paddingHorizontal: space.lg, paddingVertical: space.sm } },
  md: { variant: 'title', padding: { paddingHorizontal: space.md, paddingVertical: space.sm } },
  sm: { variant: 'headline', padding: { paddingHorizontal: space.md, paddingVertical: space.xs } },
} as const;

/** The hero was composed for about 420 dp of height; shorter screens scale the bubbles down to fit. */
const COMPOSED_HEIGHT = 420;

/**
 * The welcome illustration, built from type rather than an image so it stays sharp, light and
 * right in both directions. Decorative: one summary label for screen readers.
 * The bubbles arrive in a short stagger, then drift a few dp like conversation in the air; under the OS
 * "reduce motion" setting they simply appear and stay still.
 */
export function GreetingHero() {
  const { t } = useTranslation();
  const reducedMotion = useReducedMotion();
  const [height, setHeight] = useState(COMPOSED_HEIGHT);
  const fit = Math.min(1, Math.max(0.6, height / COMPOSED_HEIGHT));
  return (
    <View
      style={styles.hero}
      accessible
      accessibilityRole="image"
      accessibilityLabel={t('auth.welcome.greetings')}
      onLayout={(event) => setHeight(event.nativeEvent.layout.height)}
      testID="welcome-hero">
      {greetings.map((greeting, index) => (
        <Bubble key={greeting.text} greeting={greeting} index={index} fit={fit} still={reducedMotion} />
      ))}
    </View>
  );
}

function Bubble({
  greeting,
  index,
  fit,
  still,
}: {
  greeting: Greeting;
  index: number;
  fit: number;
  still: boolean;
}) {
  const { variant, padding } = sizes[greeting.size];
  const [arrive] = useState(() => new Animated.Value(still ? 1 : 0));
  const [drift] = useState(() => new Animated.Value(0));
  useEffect(() => {
    if (still) {
      arrive.setValue(1);
      return;
    }
    const entrance = Animated.timing(arrive, {
      toValue: 1,
      duration: motion.duration.slow,
      delay: index * motion.stagger,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: true,
    });
    // Each bubble drifts on its own period, so the group never moves in lockstep.
    const period = motion.drift.duration + index * 380;
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(drift, {
          toValue: 1,
          duration: period / 2,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: true,
        }),
        Animated.timing(drift, {
          toValue: 0,
          duration: period / 2,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: true,
        }),
      ]),
    );
    // One sequence, so stopping it on unmount also stops the drift that would follow the entrance.
    const motionPath = Animated.sequence([entrance, loop]);
    motionPath.start();
    return () => motionPath.stop();
  }, [arrive, drift, index, still]);
  const direction = index % 2 === 0 ? 1 : -1;
  return (
    <Animated.View
      importantForAccessibility="no-hide-descendants"
      testID={`welcome-bubble-${index}`}
      style={[
        styles.bubble,
        padding,
        bubbleCorners(greeting.tail),
        { backgroundColor: greeting.background },
        greeting.position,
        {
          opacity: arrive,
          transform: [
            { scale: fit },
            {
              translateY: Animated.add(
                arrive.interpolate({ inputRange: [0, 1], outputRange: [space.md, 0] }),
                drift.interpolate({
                  inputRange: [0, 1],
                  outputRange: [0, direction * motion.drift.distance],
                }),
              ),
            },
          ],
        },
      ]}>
      <Text variant={variant} color={greeting.foreground}>
        {greeting.text}
      </Text>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  hero: { flex: 1, minHeight: 200, backgroundColor: palette.tangerine, overflow: 'hidden' },
  bubble: { position: 'absolute' },
});
