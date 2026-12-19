import { palette, space } from '@heloyu/design-tokens';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View, type ViewStyle } from 'react-native';

import { Text } from '@/ui';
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

/**
 * The welcome illustration, built from type rather than an image so it stays sharp, light and
 * right in both directions. Decorative: one summary label for screen readers.
 */
export function GreetingHero() {
  const { t } = useTranslation();
  return (
    <View
      style={styles.hero}
      accessible
      accessibilityRole="image"
      accessibilityLabel={t('auth.welcome.greetings')}
      testID="welcome-hero">
      {greetings.map((greeting) => {
        const { variant, padding } = sizes[greeting.size];
        return (
          <View
            key={greeting.text}
            importantForAccessibility="no-hide-descendants"
            style={[
              styles.bubble,
              padding,
              bubbleCorners(greeting.tail),
              { backgroundColor: greeting.background },
              greeting.position,
            ]}>
            <Text variant={variant} color={greeting.foreground}>
              {greeting.text}
            </Text>
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  hero: { flex: 1, minHeight: 260, backgroundColor: palette.tangerine, overflow: 'hidden' },
  bubble: { position: 'absolute' },
});
