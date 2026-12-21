import type { Level } from '@heloyu/api-client';
import { color, palette, size, space } from '@heloyu/design-tokens';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { bubbleCorners, Chip, Text } from '@/ui';

import { LEVEL_STEPS } from '../data';

const BUBBLE_SIZES = [18, 24, 30, 36, 42, 48] as const;

export type LevelPickerProps = {
  value: Level;
  onChange: (level: Level) => void;
  /** The language being rated, for screen readers. */
  languageName: string;
};

/** V3 p. 4: "I get by" — six growing bubbles, A1 to C2, filled up to the chosen level. */
export function LevelPicker({ value, onChange, languageName }: LevelPickerProps) {
  const { t } = useTranslation();
  const chosen = LEVEL_STEPS.indexOf(value);
  const code = chosen >= 0 ? value.toUpperCase() : '';
  return (
    <View style={styles.root}>
      <View style={styles.heading}>
        <Text variant="headline" style={styles.grow} testID="level-name">
          {t(`onboarding.languages.level.${value}`)}
        </Text>
        <Text variant="label" tone="muted">
          {code}
        </Text>
      </View>
      <View
        accessibilityRole="radiogroup"
        accessibilityLabel={t('onboarding.languages.levelLabel', { language: languageName })}
        style={styles.bubbles}>
        {LEVEL_STEPS.map((level, index) => {
          const fill = index === chosen ? color.you : index < chosen ? palette.peach : color.surfaceMuted;
          const side = BUBBLE_SIZES[index] ?? size.touchTarget;
          return (
            <Pressable
              key={level}
              accessibilityRole="radio"
              accessibilityState={{ selected: index === chosen }}
              accessibilityLabel={`${level.toUpperCase()}, ${t(`onboarding.languages.level.${level}`)}`}
              onPress={() => onChange(level)}
              style={styles.target}
              testID={`level-${level}`}>
              <View
                style={[
                  bubbleCorners('bottomStart', side / 2),
                  { width: side, height: side, backgroundColor: fill },
                ]}
              />
            </Pressable>
          );
        })}
      </View>
      <View style={styles.notSure}>
        <Chip
          label={t('onboarding.languages.notSure')}
          role="radio"
          selected={value === 'unknown'}
          tone="ink"
          onPress={() => onChange('unknown')}
          testID="level-unknown"
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { gap: space.sm },
  heading: { flexDirection: 'row', alignItems: 'baseline', gap: space.sm },
  grow: { flex: 1 },
  bubbles: { flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'space-between' },
  target: {
    minWidth: size.touchTarget,
    minHeight: size.touchTarget,
    alignItems: 'center',
    justifyContent: 'flex-end',
  },
  notSure: { flexDirection: 'row' },
});
