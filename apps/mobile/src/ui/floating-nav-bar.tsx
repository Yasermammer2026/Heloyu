import { color, motion, radius, size as sizes, space, tone as tones } from '@heloyu/design-tokens';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Animated, I18nManager, Pressable, StyleSheet, View, type LayoutChangeEvent } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Compass, MessageCircle, UsersRound, type IconComponent } from './icons';
import { Text } from './text';
import { bubbleCorners } from './theme';
import { AnimatedPressable, usePressFeedback } from './use-press-feedback';
import { useReducedMotion } from './use-reduced-motion';

export type NavPlace = 'people' | 'talk' | 'explore';

export type FloatingNavBarProps = {
  current: NavPlace;
  onNavigate: (place: NavPlace) => void;
  /** Only a real count (e.g. rooms with something new); nothing is shown for 0 or undefined. */
  talkBadge?: number;
  testID?: string;
};

const BAR_HEIGHT = 64;
const TALK_SIZE = 60;
const MARGIN = space.md;

/** Space a screen must leave at its bottom so the bar never covers its last item. */
export function useNavBarSpace(): number {
  const insets = useSafeAreaInsets();
  return BAR_HEIGHT + MARGIN + Math.max(insets.bottom, space.sm) + space.md;
}

/**
 * The floating ink bar (V3 pp. 10–15): People, a raised tangerine Talk bubble, Explore. The current place
 * has a brighter icon, a bold label and a small marker, so it never relies on colour alone. The marker
 * slides between places with the gentle spring; a pressed item settles with the small press spring.
 * It sits above the system gesture area. Hidden on questions, introductions and rooms (by the layout).
 */
export function FloatingNavBar({ current, onNavigate, talkBadge, testID = 'nav-bar' }: FloatingNavBarProps) {
  const { t } = useTranslation();
  const insets = useSafeAreaInsets();
  const reduced = useReducedMotion();
  const [centres, setCentres] = useState<Partial<Record<NavPlace, number>>>({});
  const [barWidth, setBarWidth] = useState(0);
  const [marker] = useState(() => new Animated.Value(0));
  const centre = centres[current];
  // The marker is anchored at the bar's start edge; React Native swaps `left` to the right in Arabic, so the
  // physical offset is measured from whichever edge it is anchored to.
  const swapped = I18nManager.isRTL && I18nManager.doLeftAndRightSwapInRTL;
  const target =
    centre === undefined ? undefined : swapped ? centre + MARKER / 2 - barWidth : centre - MARKER / 2;

  useEffect(() => {
    if (target === undefined) return;
    if (reduced) {
      marker.setValue(target);
      return;
    }
    Animated.spring(marker, {
      toValue: target,
      useNativeDriver: true,
      damping: motion.spring.gentle.damping,
      stiffness: motion.spring.gentle.stiffness,
      mass: motion.spring.gentle.mass,
    }).start();
  }, [target, reduced, marker]);

  const measure = (place: NavPlace) => (event: LayoutChangeEvent) => {
    const { x, width } = event.nativeEvent.layout;
    setCentres((previous) => ({ ...previous, [place]: x + width / 2 }));
  };

  return (
    <View
      pointerEvents="box-none"
      style={[styles.dock, { bottom: Math.max(insets.bottom, space.sm) + MARGIN }]}
      testID={testID}>
      <View
        accessibilityRole="tablist"
        accessibilityLabel={t('ui.nav.label')}
        onLayout={(event) => setBarWidth(event.nativeEvent.layout.width)}
        style={styles.bar}>
        <Place
          place="people"
          icon={UsersRound}
          current={current}
          onNavigate={onNavigate}
          onLayout={measure('people')}
        />
        <TalkPlace current={current} onNavigate={onNavigate} badge={talkBadge} onLayout={measure('talk')} />
        <Place
          place="explore"
          icon={Compass}
          current={current}
          onNavigate={onNavigate}
          onLayout={measure('explore')}
        />
        {target !== undefined && current !== 'talk' ? (
          <Animated.View
            testID={`${testID}-marker`}
            style={[styles.marker, { transform: [{ translateX: marker }] }]}
          />
        ) : null}
      </View>
    </View>
  );
}

const MARKER = 16;

type PlaceProps = {
  place: NavPlace;
  icon: IconComponent;
  current: NavPlace;
  onNavigate: (place: NavPlace) => void;
  onLayout: (event: LayoutChangeEvent) => void;
};

function Place({ place, icon: Icon, current, onNavigate, onLayout }: PlaceProps) {
  const { t } = useTranslation();
  const selected = place === current;
  const press = usePressFeedback();
  const foreground = selected ? tones.ink.foreground : color.navInactive;
  return (
    <AnimatedPressable
      accessibilityRole="tab"
      accessibilityLabel={t(`ui.nav.${place}`)}
      accessibilityState={{ selected }}
      onPress={() => onNavigate(place)}
      onPressIn={press.onPressIn}
      onPressOut={press.onPressOut}
      onLayout={onLayout}
      testID={`nav-${place}`}
      style={[styles.place, press.style]}>
      <Icon color={foreground} size={sizes.iconLarge} strokeWidth={selected ? 2.5 : 2} />
      <Text variant="note" weight={selected ? 700 : 500} color={foreground} numberOfLines={1}>
        {t(`ui.nav.${place}`)}
      </Text>
    </AnimatedPressable>
  );
}

type TalkPlaceProps = {
  current: NavPlace;
  onNavigate: (place: NavPlace) => void;
  badge?: number;
  onLayout: (event: LayoutChangeEvent) => void;
};

function TalkPlace({ current, onNavigate, badge, onLayout }: TalkPlaceProps) {
  const { t } = useTranslation();
  const selected = current === 'talk';
  const press = usePressFeedback();
  const count = badge && badge > 0 ? badge : 0;
  const label = count > 0 ? `${t('ui.nav.talk')}, ${t('ui.nav.talkBadge', { count })}` : t('ui.nav.talk');
  return (
    <Pressable
      accessibilityRole="tab"
      accessibilityLabel={label}
      accessibilityState={{ selected }}
      onPress={() => onNavigate('talk')}
      onPressIn={press.onPressIn}
      onPressOut={press.onPressOut}
      onLayout={onLayout}
      testID="nav-talk"
      style={styles.place}>
      <Animated.View style={[styles.talk, bubbleCorners('bottomStart', TALK_SIZE / 2.2), press.style]}>
        <MessageCircle
          color={tones.you.foreground}
          size={sizes.iconLarge}
          strokeWidth={selected ? 2.75 : 2.25}
        />
        {count > 0 ? (
          <View style={styles.badge} testID="nav-talk-badge">
            <Text variant="overline" color={tones.sun.foreground} style={styles.badgeText}>
              {count > 9 ? '9+' : String(count)}
            </Text>
          </View>
        ) : null}
      </Animated.View>
      <Text
        variant="note"
        weight={selected ? 700 : 500}
        color={selected ? tones.ink.foreground : color.navInactive}>
        {t('ui.nav.talk')}
      </Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  dock: { position: 'absolute', left: space.lg, right: space.lg, alignItems: 'stretch' },
  bar: {
    height: BAR_HEIGHT,
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-around',
    backgroundColor: tones.ink.background,
    borderRadius: radius.lg + space.sm,
    paddingBottom: space.sm,
    shadowColor: color.text,
    shadowOpacity: 0.16,
    shadowRadius: 24,
    shadowOffset: { width: 0, height: 8 },
    elevation: 8,
  },
  place: {
    minWidth: sizes.touchTarget + space.lg,
    minHeight: sizes.touchTarget,
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: space.xxs,
  },
  talk: {
    width: TALK_SIZE,
    height: TALK_SIZE,
    marginTop: -TALK_SIZE / 2,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: tones.you.background,
    borderWidth: 4,
    borderColor: tones.ink.background,
  },
  badge: {
    position: 'absolute',
    top: -space.xs,
    end: -space.xs,
    minWidth: 22,
    height: 22,
    borderRadius: 11,
    paddingHorizontal: space.xs,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: tones.sun.background,
  },
  badgeText: { letterSpacing: 0 },
  marker: {
    position: 'absolute',
    bottom: space.xs - 2,
    left: 0,
    width: MARKER,
    height: 3,
    borderRadius: 2,
    backgroundColor: tones.you.background,
  },
});
