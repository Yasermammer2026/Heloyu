import { size as sizes, tone as tones, type ToneName } from '@heloyu/design-tokens';
import { Image } from 'expo-image';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { hasArabic } from './script';
import { Text } from './text';
import { bubbleCorners } from './theme';

export type AvatarProps = {
  name: string;
  /** Private, authorised image URL. Without one the initials are shown. */
  imageUri?: string;
  /** Ring = the person's colour (V3 p. 1). */
  ringTone?: ToneName;
  size?: number;
  /** Faded when the person is away. */
  away?: boolean;
  testID?: string;
};

/** First letter of up to two words; Arabic names use one letter (initials are not an Arabic convention). */
export function initialsOf(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  const take = hasArabic(name) ? 1 : 2;
  return words
    .slice(0, take)
    .map((word) => Array.from(word)[0] ?? '')
    .join('')
    .toLocaleUpperCase();
}

/** A person as a bubble: their colour as a ring, a portrait or initials inside. */
export function Avatar({
  name,
  imageUri,
  ringTone = 'you',
  size = sizes.avatar,
  away = false,
  testID,
}: AvatarProps) {
  const { t } = useTranslation();
  const ring = tones[ringTone];
  const inner = size - 8;
  return (
    <View
      accessible
      accessibilityRole="image"
      accessibilityLabel={away ? t('ui.avatarAway', { name }) : name}
      testID={testID}
      style={[
        styles.ring,
        bubbleCorners('bottomStart', size / 2.4),
        { width: size, height: size, borderColor: ring.background, opacity: away ? 0.45 : 1 },
      ]}>
      <View
        style={[
          styles.inner,
          bubbleCorners('bottomStart', inner / 2.4),
          { width: inner, height: inner, backgroundColor: imageUri ? 'transparent' : ring.background },
        ]}>
        {imageUri ? (
          <Image source={{ uri: imageUri }} style={StyleSheet.absoluteFill} contentFit="cover" />
        ) : (
          <Text
            variant="bodyStrong"
            color={ring.foreground}
            style={{ fontSize: inner * 0.38, lineHeight: inner * 0.5 }}>
            {initialsOf(name)}
          </Text>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  ring: { borderWidth: 3, alignItems: 'center', justifyContent: 'center' },
  inner: { alignItems: 'center', justifyContent: 'center', overflow: 'hidden' },
});
