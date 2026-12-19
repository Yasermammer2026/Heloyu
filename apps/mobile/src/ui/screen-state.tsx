import { color, motion, space } from '@heloyu/design-tokens';
import { MessageCircle, WifiOff } from './icons';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Animated, StyleSheet, View } from 'react-native';

import { Button, type ButtonVariant } from './button';
import { Text } from './text';
import { bubbleCorners } from './theme';
import { useReducedMotion } from './use-reduced-motion';

export type ScreenStateKind = 'loading' | 'empty' | 'offline' | 'error';

export type ScreenStateAction = { label: string; onPress: () => void };

export type ScreenStateProps = {
  kind: ScreenStateKind;
  title?: string;
  message?: string;
  /** Main action; for `error`, pass `onRetry` instead to get "Try again". */
  action?: ScreenStateAction;
  /** Quiet text-link alternative (V3 p. 2 "Talk now instead"). */
  secondaryAction?: ScreenStateAction;
  onRetry?: () => void;
  testID?: string;
};

const actionVariant: Record<ScreenStateKind, ButtonVariant> = {
  loading: 'primary',
  empty: 'you',
  offline: 'primary',
  error: 'primary',
};

/** V3 p. 2: loading, empty, offline and error states share one calm layout and voice. */
export function ScreenState({
  kind,
  title,
  message,
  action,
  secondaryAction,
  onRetry,
  testID = `screen-state-${kind}`,
}: ScreenStateProps) {
  const { t } = useTranslation();
  const defaults = {
    loading: { title: t('ui.state.loadingTitle'), message: undefined },
    empty: { title: t('ui.state.emptyTitle'), message: t('ui.state.emptyMessage') },
    offline: { title: t('ui.state.offlineTitle'), message: t('ui.state.offlineMessage') },
    error: { title: t('ui.state.errorTitle'), message: t('ui.state.errorMessage') },
  }[kind];
  const main = action ?? (onRetry ? { label: t('ui.state.retry'), onPress: onRetry } : undefined);
  const loading = kind === 'loading';
  return (
    <View
      accessibilityLiveRegion="polite"
      accessibilityRole={loading ? 'progressbar' : undefined}
      accessibilityState={loading ? { busy: true } : undefined}
      style={styles.root}
      testID={testID}>
      <Illustration kind={kind} />
      <Text variant={loading ? 'bodyStrong' : 'title'} align="center">
        {title ?? defaults.title}
      </Text>
      {(message ?? defaults.message) ? <Text align="center">{message ?? defaults.message}</Text> : null}
      {/* V3 p. 2 centres the actions under the message. */}
      {main ? (
        <View style={styles.action} testID={`${testID}-action`}>
          <Button label={main.label} variant={actionVariant[kind]} onPress={main.onPress} />
        </View>
      ) : null}
      {secondaryAction ? (
        <View style={styles.action}>
          <Button label={secondaryAction.label} variant="ghost" onPress={secondaryAction.onPress} />
        </View>
      ) : null}
    </View>
  );
}

/** Two speech bubbles, drawn with views so they mirror and scale (no raster assets). */
function Illustration({ kind }: { kind: ScreenStateKind }) {
  if (kind === 'empty') {
    return (
      <View style={[styles.emptyBubble, bubbleCorners('bottomStart', 36)]}>
        <MessageCircle color={color.textMuted} size={30} />
      </View>
    );
  }
  return (
    <View style={styles.pair} importantForAccessibility="no-hide-descendants">
      <View style={[styles.back, bubbleCorners('bottomStart', 30)]}>
        {kind === 'offline' ? <WifiOff color={color.textInverse} size={26} /> : null}
      </View>
      <View style={[styles.front, bubbleCorners('bottomEnd', 26)]}>
        {kind === 'loading' ? <TypingDots /> : null}
        {kind === 'error' ? (
          <Text variant="title" align="center">
            ?
          </Text>
        ) : null}
      </View>
    </View>
  );
}

function TypingDots() {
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
    <View style={styles.dots}>
      {[0, 1, 2].map((index) => (
        <Animated.View
          key={index}
          style={[
            styles.dot,
            {
              opacity: pulse.interpolate({
                inputRange: [0, 1],
                outputRange: index === 1 ? [1, 0.35] : [0.35, 1],
              }),
            },
          ]}
        />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: space.md, padding: space.lg },
  action: { alignSelf: 'center' },
  pair: { width: 140, height: 96, marginBottom: space.sm },
  back: {
    position: 'absolute',
    start: 0,
    top: 0,
    width: 88,
    height: 72,
    backgroundColor: color.text,
    alignItems: 'center',
    justifyContent: 'center',
  },
  front: {
    position: 'absolute',
    end: 0,
    bottom: 0,
    width: 88,
    height: 70,
    backgroundColor: color.you,
    alignItems: 'center',
    justifyContent: 'center',
  },
  emptyBubble: {
    width: 104,
    height: 104,
    borderWidth: 2,
    borderStyle: 'dashed',
    borderColor: color.border,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: space.sm,
  },
  dots: { flexDirection: 'row', gap: space.xs + space.xxs },
  dot: { width: 10, height: 10, borderRadius: 5, backgroundColor: color.text },
});
