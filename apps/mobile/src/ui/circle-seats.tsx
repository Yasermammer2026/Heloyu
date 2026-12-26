import { color, motion, personTones, type PersonTone } from '@heloyu/design-tokens';
import { useEffect, useState } from 'react';
import {
  Animated,
  Easing,
  I18nManager,
  StyleSheet,
  View,
  type StyleProp,
  type ViewStyle,
} from 'react-native';

import { PersonBubble } from './person-bubble';
import { useReduceMotionSetting } from './use-reduced-motion';
import { BREATH_MS } from './waiting-rings';

export type Seat = { name: string; tone?: PersonTone; imageUri?: string; test?: boolean } | null;

export type CircleSeatsProps = {
  /** Seats in order; `null` is a free seat. Names are shown only once the circle is open. */
  seats: Seat[];
  /** Five, unless the circle rules change. */
  capacity?: number;
  size?: number;
  /** People appear one by one (the circle opening); otherwise they are simply there. */
  reveal?: boolean;
  /** Spoken summary, e.g. "3 of 5 seats taken" or "2 of 3 said yes". */
  accessibilityLabel: string;
  style?: StyleProp<ViewStyle>;
  testID?: string;
};

/** A loose ring: angles from the top, with small radius differences so it reads as people, not a dial. */
const LOOSENESS = [1, 0.94, 1.02, 0.96, 1.0];

/** The colour of the person in seat `index` (seat 0 is me when I'm in the circle). */
export function seatTone(index: number, includesMe: boolean): PersonTone {
  if (includesMe && index === 0) return 'you';
  const others = includesMe ? index - 1 : index;
  return personTones[others % personTones.length] ?? 'partner';
}

/**
 * Five seats in a loose ring (brief 5.3.9). Free seats are a soft tint that breathes gently; never dashed
 * boxes. A circle uses its members' colours, never lilac.
 */
export function CircleSeats({
  seats,
  capacity = 5,
  size = 260,
  reveal = false,
  accessibilityLabel,
  style,
  testID,
}: CircleSeatsProps) {
  const reduced = useReduceMotionSetting();
  // Motion waits for the OS answer, so reduced-motion users never see it start.
  const animate = reduced === false;
  const slots = Array.from({ length: capacity }, (_, index) => seats[index] ?? null);
  const seatSize = Math.round(size * 0.3);
  const radiusOf = (index: number) => (size / 2 - seatSize / 2) * (LOOSENESS[index % LOOSENESS.length] ?? 1);
  const [breath] = useState(() => new Animated.Value(0));
  const [arrivals] = useState(() => slots.map(() => new Animated.Value(reveal ? 0 : 1)));

  useEffect(() => {
    if (!animate) return;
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
  }, [animate, breath]);

  useEffect(() => {
    if (reveal && reduced === null) return; // seats wait at their start until the OS answers
    if (!reveal || !animate) {
      for (const value of arrivals) value.setValue(1);
      return;
    }
    const sequence = Animated.stagger(
      motion.stagger * 3,
      arrivals.map((value) =>
        Animated.timing(value, { toValue: 1, duration: motion.duration.slow, useNativeDriver: true }),
      ),
    );
    sequence.start();
    return () => sequence.stop();
  }, [reveal, reduced, animate, arrivals]);

  const freeOpacity = breath.interpolate({ inputRange: [0, 1], outputRange: [0.55, 0.9] });
  const mirror = I18nManager.isRTL ? -1 : 1;
  return (
    <View
      accessible
      accessibilityRole="image"
      accessibilityLabel={accessibilityLabel}
      testID={testID}
      style={[{ width: size, height: size, alignSelf: 'center' }, style]}>
      {slots.map((seat, index) => {
        const angle = -Math.PI / 2 + (index * 2 * Math.PI) / capacity;
        const left = size / 2 + mirror * Math.cos(angle) * radiusOf(index) - seatSize / 2;
        const top = size / 2 + Math.sin(angle) * radiusOf(index) - seatSize / 2;
        const arrival = arrivals[index] ?? new Animated.Value(1);
        return (
          <Animated.View
            key={index}
            testID={testID ? `${testID}-${seat ? 'person' : 'free'}-${index}` : undefined}
            style={[
              styles.seat,
              {
                left,
                top,
                width: seatSize,
                height: seatSize,
                opacity: seat ? arrival : freeOpacity,
                transform: seat
                  ? [{ scale: arrival.interpolate({ inputRange: [0, 1], outputRange: [0.8, 1] }) }]
                  : [],
              },
            ]}>
            {seat ? (
              <PersonBubble
                name={seat.name}
                tone={seat.tone ?? seatTone(index, false)}
                imageUri={seat.imageUri}
                test={seat.test}
                size={seatSize}
                decorative
              />
            ) : (
              <View style={[styles.free, { borderRadius: seatSize / 2 }]} />
            )}
          </Animated.View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  seat: { position: 'absolute' },
  free: { flex: 1, backgroundColor: color.surfaceMuted },
});
