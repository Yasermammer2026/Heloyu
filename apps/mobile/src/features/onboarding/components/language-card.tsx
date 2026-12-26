import type { CatalogueLanguage } from '@heloyu/api-client';
import { color, radius, space, tone as tones } from '@heloyu/design-tokens';
import { Pressable, StyleSheet } from 'react-native';

import { bubbleCorners, Text } from '@/ui';

export type LanguageCardProps = {
  language: CatalogueLanguage;
  selected: boolean;
  onPress: () => void;
};

/** A language as V3 p. 4 shows it: its own name large, the interface-language name below. */
export function LanguageCard({ language, selected, onPress }: LanguageCardProps) {
  const foreground = selected ? tones.partner.foreground : color.text;
  return (
    <Pressable
      accessibilityRole="radio"
      accessibilityState={{ checked: selected }}
      accessibilityLabel={`${language.native_name}, ${language.name}`}
      onPress={onPress}
      style={({ pressed }) => [
        styles.card,
        bubbleCorners('bottomStart', radius.md + space.xs),
        selected ? styles.selected : styles.unselected,
        pressed && styles.pressed,
      ]}
      testID={`language-card-${language.code}`}>
      {/* Names wrap onto a second line rather than being cut ("Egyptian Ara…", brief §5.8). */}
      <Text variant="headline" color={foreground} numberOfLines={2} align="center">
        {language.native_name}
      </Text>
      <Text variant="note" color={foreground} numberOfLines={2} align="center">
        {language.name}
      </Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: {
    flexBasis: '30%',
    flexGrow: 1,
    minHeight: 88,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: space.sm,
    paddingVertical: space.md,
    gap: space.xxs,
  },
  selected: { backgroundColor: color.partner },
  unselected: { backgroundColor: color.surface, borderWidth: 1.5, borderColor: color.controlBorder },
  pressed: { opacity: 0.85 },
});
