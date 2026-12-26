import { color, radius, space, tone as tones, type PersonTone } from '@heloyu/design-tokens';
import { Image } from 'expo-image';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { Text } from './text';
import { bubbleCorners, type BubbleTail } from './theme';

export type PersonBubbleProps = {
  name: string;
  /** The person's colour: tangerine is me, teal my partner, then sun, sky and peach in a circle. */
  tone?: PersonTone;
  size?: number;
  /** A private, authorised image URL. Without one, the initial is the design, not a placeholder. */
  imageUri?: string;
  tail?: BubbleTail;
  /** A local test person (development only): labelled "Test" wherever they appear. */
  test?: boolean;
  /** Decorative copies (e.g. a second rendering in a pair) are hidden from screen readers. */
  outlined?: boolean;
  decorative?: boolean;
  style?: StyleProp<ViewStyle>;
  testID?: string;
};

/** The first letter of a name, one grapheme, uppercased where the script has case. */
export function initialOf(name: string): string {
  return (Array.from(name.trim())[0] ?? '').toLocaleUpperCase();
}

/**
 * A person as a large speech bubble in their own colour with one elegant initial (Phase 4, brief 5.1.4).
 * Designed first for people without a photo: it must look intended, never like something missing.
 */
export function PersonBubble({
  name,
  tone = 'partner',
  size = 112,
  imageUri,
  tail = 'bottomStart',
  test = false,
  outlined = false,
  decorative = false,
  style,
  testID,
}: PersonBubbleProps) {
  const { t } = useTranslation();
  const palette = tones[tone];
  const round = size / 2.3;
  return (
    <View
      accessible={!decorative}
      accessibilityElementsHidden={decorative}
      importantForAccessibility={decorative ? 'no-hide-descendants' : 'auto'}
      accessibilityRole="image"
      accessibilityLabel={decorative ? undefined : test ? t('ui.testPersonLabel', { name }) : name}
      testID={testID}
      style={[{ width: size, height: size }, style]}>
      <View
        testID={outlined && testID ? `${testID}-outline` : undefined}
        style={[
          styles.bubble,
          outlined && { borderWidth: space.xs, borderColor: color.background },
          bubbleCorners(tail, round),
          { width: size, height: size, backgroundColor: imageUri ? color.surfaceMuted : palette.background },
        ]}>
        {imageUri ? (
          <Image source={{ uri: imageUri }} style={StyleSheet.absoluteFill} contentFit="cover" />
        ) : (
          <Text
            variant="display"
            color={palette.foreground}
            accessibilityElementsHidden
            importantForAccessibility="no"
            style={{ fontSize: size * 0.44, lineHeight: size * 0.6, letterSpacing: 0 }}>
            {initialOf(name)}
          </Text>
        )}
      </View>
      {test ? <TestLabel style={styles.testLabel} /> : null}
    </View>
  );
}

export type TestLabelProps = { style?: StyleProp<ViewStyle>; testID?: string };

/** A clear "Test" mark on local test people (brief 4.8), in English and Arabic. */
export function TestLabel({ style, testID = 'test-label' }: TestLabelProps) {
  const { t } = useTranslation();
  return (
    <View style={[styles.label, style]} testID={testID}>
      <Text variant="overline" color={tones.ink.foreground}>
        {t('ui.testPerson')}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  bubble: { alignItems: 'center', justifyContent: 'center', overflow: 'hidden' },
  label: {
    alignSelf: 'flex-start',
    backgroundColor: tones.ink.background,
    borderRadius: radius.full,
    paddingHorizontal: space.sm,
    paddingVertical: space.xxs,
  },
  testLabel: { position: 'absolute', bottom: -space.xs, alignSelf: 'center' },
});
