import { color, space } from '@heloyu/design-tokens';
import { ChevronLeft } from './icons';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { IconButton } from './icon-button';

export type ProgressDotsProps = { total: number; current: number; testID?: string };

/** Onboarding progress (V3 pp. 4–7): done and upcoming dots, the current step a longer pill. */
export function ProgressDots({ total, current, testID }: ProgressDotsProps) {
  const { t } = useTranslation();
  const step = Math.min(Math.max(current, 1), total);
  return (
    <View
      accessible
      accessibilityRole="progressbar"
      accessibilityLabel={t('ui.stepOf', { current: step, total })}
      accessibilityValue={{ min: 1, max: total, now: step }}
      style={styles.dots}
      testID={testID}>
      {Array.from({ length: total }, (_, index) => {
        const position = index + 1;
        return (
          <View
            key={position}
            style={[
              styles.dot,
              position === step && styles.current,
              { backgroundColor: position <= step ? color.text : color.border },
            ]}
          />
        );
      })}
    </View>
  );
}

export type StepHeaderProps = ProgressDotsProps & { onBack?: () => void };

/** Back control at the start, progress dots centred (mirrors in Arabic). */
export function StepHeader({ onBack, ...progress }: StepHeaderProps) {
  const { t } = useTranslation();
  return (
    <View style={styles.header}>
      <View style={styles.side}>
        {onBack ? (
          <IconButton icon={ChevronLeft} mirrored accessibilityLabel={t('ui.back')} onPress={onBack} />
        ) : null}
      </View>
      <ProgressDots {...progress} />
      <View style={styles.side} />
    </View>
  );
}

const styles = StyleSheet.create({
  dots: { flexDirection: 'row', alignItems: 'center', gap: space.xs + space.xxs },
  dot: { width: 8, height: 8, borderRadius: 4 },
  current: { width: 28 },
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: 48 },
  side: { width: 48 },
});
