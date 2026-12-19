import { size, space, tone as tones } from '@heloyu/design-tokens';
import { Eye, EyeOff, Lock, type IconComponent } from './icons';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet } from 'react-native';

import { Text } from './text';
import { hitSlopFor } from './theme';

export type VisibilityTier = 'matches' | 'close' | 'hidden';

const tierStyle: Record<
  VisibilityTier,
  { tone: { background: string; foreground: string }; icon: IconComponent }
> = {
  matches: { tone: tones.partner, icon: Eye },
  close: { tone: tones.sun, icon: Lock },
  hidden: { tone: tones.muted, icon: EyeOff },
};

export type VisibilityPillProps = {
  tier: VisibilityTier;
  /** The profile line this pill controls, e.g. "Home" (announced to screen readers). */
  field: string;
  onPress?: () => void;
  testID?: string;
};

/** "Tap the eye to choose who sees each line" (V3 p. 27): Matches · Close · Hidden. */
export function VisibilityPill({ tier, field, onPress, testID }: VisibilityPillProps) {
  const { t } = useTranslation();
  const { tone, icon: Icon } = tierStyle[tier];
  const label = t(`ui.visibility.${tier}`);
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={t('ui.visibility.label', { field, tier: label })}
      accessibilityHint={t('ui.visibility.hint')}
      disabled={!onPress}
      hitSlop={hitSlopFor(0, size.chip)}
      onPress={onPress}
      testID={testID}
      style={({ pressed }) => [styles.pill, { backgroundColor: tone.background }, pressed && styles.pressed]}>
      <Icon color={tone.foreground} size={18} />
      <Text variant="label" color={tone.foreground}>
        {label}
      </Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  pill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.xs + space.xxs,
    minHeight: size.chip,
    paddingHorizontal: space.md,
    borderRadius: 999,
  },
  pressed: { opacity: 0.8 },
});
