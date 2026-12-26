import { space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Button, Sheet, Text } from '@/ui';

export type TakeBreakSheetProps = {
  name: string;
  visible: boolean;
  onClose: () => void;
  onConfirm: () => void;
  pending: boolean;
  failed: boolean;
};

/**
 * "Take a break" (CIR-10): what stays, that the partner will see it, and that you may ask to meet
 * someone new meanwhile. No reason and no end date. Someone who wants no introductions at all is pointed
 * to the existing pause. One button starts it, one cancels. Nothing here speaks about the partner meeting
 * anyone (owner's decision).
 */
export function TakeBreakSheet({ name, visible, onClose, onConfirm, pending, failed }: TakeBreakSheetProps) {
  const { t } = useTranslation();
  const router = useRouter();
  return (
    <Sheet visible={visible} onClose={onClose} title={t('people.takeBreak.title')} testID="take-break">
      <View style={styles.lines}>
        <Text>{t('people.takeBreak.stays')}</Text>
        <Text>{t('people.takeBreak.seen', { name })}</Text>
        <Text>{t('people.takeBreak.meanwhile')}</Text>
        <Text tone="muted">{t('people.takeBreak.whenever')}</Text>
      </View>
      <View style={styles.pause}>
        <Text variant="note" tone="muted">
          {t('people.takeBreak.pause')}
        </Text>
        <Button
          label={t('people.takeBreak.openSettings')}
          variant="ghost"
          onPress={() => {
            onClose();
            router.push('/profile');
          }}
          testID="take-break-settings"
        />
      </View>
      {failed ? (
        <Text tone="danger" accessibilityRole="alert" testID="take-break-error">
          {t('people.failed')}
        </Text>
      ) : null}
      <View style={styles.actions}>
        <Button
          label={t('people.takeBreak.start')}
          variant="you"
          size="lg"
          fullWidth
          loading={pending}
          onPress={onConfirm}
          testID="take-break-confirm"
        />
        <Button
          label={t('people.takeBreak.cancel')}
          variant="secondary"
          fullWidth
          onPress={onClose}
          testID="take-break-cancel"
        />
      </View>
    </Sheet>
  );
}

const styles = StyleSheet.create({
  lines: { gap: space.sm },
  pause: { gap: space.xs, alignItems: 'flex-start' },
  actions: { gap: space.sm, marginTop: space.sm },
});
