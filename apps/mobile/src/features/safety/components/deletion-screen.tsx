import { space, tone as tones } from '@heloyu/design-tokens';
import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { endSession, updateAccount } from '@/features/auth/public';
import { api } from '@/lib/api';
import { Button, Screen, ScreenState, Text } from '@/ui';
import { FarewellArt } from '@/ui/illustrations';
import { LogOut } from '@/ui/icons';

import { useDeletion } from '../data';
import { safetyError } from '../errors';
import { formatDate } from '../format';

/** Signing in during the deletion grace period lands here: the date, and the way back. */
export function DeletionScreen() {
  const { t, i18n } = useTranslation();
  const deletion = useDeletion();
  const [problem, setProblem] = useState<string | null>(null);
  const keep = useMutation({
    mutationFn: async () => {
      await api.cancelDeletion();
      updateAccount(await api.me());
    },
    onError: (error) => setProblem(safetyError(error, t)),
  });

  let body;
  if (deletion.isError) body = <ScreenState kind="error" onRetry={() => void deletion.refetch()} />;
  else if (!deletion.data) body = <ScreenState kind="loading" />;
  else
    body = (
      <Text variant="body" testID="deletion-date">
        {deletion.data.scheduled_for
          ? t('safety.deletion.scheduled', { date: formatDate(deletion.data.scheduled_for, i18n.language) })
          : ''}
      </Text>
    );
  return (
    <Screen
      header={
        <Text variant="display" color={tones.you.foreground}>
          {t('safety.deletion.scheduledTitle')}
        </Text>
      }
      headerColor={tones.you.background}
      testID="deletion-screen">
      <View style={styles.body}>
        <FarewellArt width={176} testID="deletion-art" />
        {body}
        {problem ? (
          <Text tone="danger" accessibilityRole="alert" testID="deletion-error">
            {problem}
          </Text>
        ) : null}
        <Button
          label={t('safety.deletion.cancel')}
          loading={keep.isPending}
          onPress={() => {
            setProblem(null);
            keep.mutate();
          }}
          fullWidth
          size="lg"
          testID="deletion-cancel"
        />
        <Button
          label={t('safety.deletion.signOut')}
          icon={LogOut}
          variant="ghost"
          onPress={() => void endSession(api.signOut)}
          testID="deletion-sign-out"
        />
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({ body: { gap: space.lg } });
