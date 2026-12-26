import type { QuietHours } from '@heloyu/api-client';
import { space } from '@heloyu/design-tokens';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Button, ChipGroup, Sheet, Text } from '@/ui';

const HOURS = Array.from({ length: 24 }, (_, hour) => `${String(hour).padStart(2, '0')}:00`);

export type QuietHoursSheetProps = {
  visible: boolean;
  value: QuietHours;
  onSave: (hours: Pick<QuietHours, 'start' | 'end'>) => void;
  onClose: () => void;
};

/** Quiet hours as two simple hour lists (brief §5.8), in the person's own time zone. */
export function QuietHoursSheet({ visible, value, onSave, onClose }: QuietHoursSheetProps) {
  const { t } = useTranslation();
  // Times saved earlier on other minutes still show; the lists offer whole hours.
  const [start, setStart] = useState(value.start);
  const [end, setEnd] = useState(value.end);
  const same = start === end;
  const options = (current: string) =>
    [...new Set([...HOURS, current])]
      .sort()
      .map((hour) => ({ value: hour, label: hour, tone: 'ink' as const }));
  return (
    <Sheet
      visible={visible}
      onClose={onClose}
      title={t('profile.settings.quiet.change')}
      testID="quiet-sheet">
      <Text variant="note" tone="muted">
        {t('profile.settings.quiet.note')}
      </Text>
      <ChipGroup
        label={t('profile.settings.quiet.from')}
        value={start}
        onChange={setStart}
        options={options(value.start)}
        testID="quiet-from"
      />
      <ChipGroup
        label={t('profile.settings.quiet.until')}
        value={end}
        onChange={setEnd}
        options={options(value.end)}
        testID="quiet-until"
      />
      {same ? (
        <Text tone="danger" accessibilityRole="alert" testID="quiet-same">
          {t('profile.settings.quiet.same')}
        </Text>
      ) : null}
      <View style={styles.actions}>
        <Button
          label={t('profile.settings.quiet.save')}
          disabled={same}
          onPress={() => onSave({ start, end })}
          testID="quiet-save"
        />
      </View>
    </Sheet>
  );
}

const styles = StyleSheet.create({ actions: { paddingTop: space.sm } });
