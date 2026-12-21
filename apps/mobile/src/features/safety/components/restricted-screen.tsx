import { space, tone as tones } from '@heloyu/design-tokens';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { endSession, updateAccount } from '@/features/auth/public';
import { api } from '@/lib/api';
import { Button, Card, Screen, ScreenState, Text, TextField } from '@/ui';
import { PauseArt } from '@/ui/illustrations';
import { LifeBuoy, LogOut } from '@/ui/icons';

import { useAppeal, useRestriction } from '../data';
import { safetyError } from '../errors';
import { formatDate } from '../format';
import { SupportSheet } from './support-sheet';

/** The only screen a restricted account sees: why, until when, one appeal, support and sign out (SAF-03). */
export function RestrictedScreen() {
  const { t, i18n } = useTranslation();
  const restriction = useRestriction();
  const appeal = useAppeal();
  const [message, setMessage] = useState('');
  const [problem, setProblem] = useState<string | null>(null);
  const [support, setSupport] = useState(false);

  const lifted = restriction.data?.restriction === null;
  useEffect(() => {
    // Lifted (ended, or an appeal succeeded): reload the account so the app opens again.
    if (lifted)
      void api
        .me()
        .then(updateAccount)
        .catch(() => undefined);
  }, [lifted]);

  const data = restriction.data?.restriction;
  let body;
  if (restriction.isError) body = <ScreenState kind="error" onRetry={() => void restriction.refetch()} />;
  else if (!data) body = <ScreenState kind="loading" />;
  else {
    const decided = data.appeal?.status === 'upheld';
    body = (
      <>
        <Text variant="body">{t('safety.restricted.intro')}</Text>
        <Card tone="surface">
          <View style={styles.card}>
            <Text variant="label" testID="restricted-reason">
              {t('safety.restricted.reason', { reason: t(`safety.report.categories.${data.reason}`) })}
            </Text>
            {data.message ? (
              <Text variant="body" testID="restricted-message">
                {data.message}
              </Text>
            ) : null}
            <Text variant="note" tone="muted" testID="restricted-until">
              {data.ends_at
                ? t('safety.restricted.until', { date: formatDate(data.ends_at, i18n.language) })
                : t('safety.restricted.indefinitely')}
            </Text>
          </View>
        </Card>
        {data.appeal ? (
          <Text variant="body" accessibilityRole="alert" testID="appeal-status">
            {decided ? t('safety.restricted.appealUpheld') : t('safety.restricted.appealSent')}
          </Text>
        ) : (
          <View style={styles.section}>
            <Text variant="title">{t('safety.restricted.appealTitle')}</Text>
            <TextField
              label={t('safety.restricted.appealTitle')}
              hideLabel
              helper={t('safety.restricted.appealHint')}
              value={message}
              onChangeText={setMessage}
              maxLength={2000}
              multiline
              testID="appeal-message"
            />
            {problem ? (
              <Text tone="danger" accessibilityRole="alert" testID="appeal-error">
                {problem}
              </Text>
            ) : null}
            <Button
              label={t('safety.restricted.appealSend')}
              disabled={message.trim().length === 0}
              loading={appeal.isPending}
              onPress={() => {
                setProblem(null);
                appeal.mutate(message.trim(), { onError: (error) => setProblem(safetyError(error, t)) });
              }}
              fullWidth
              testID="appeal-send"
            />
          </View>
        )}
      </>
    );
  }
  return (
    <Screen
      header={
        <Text variant="display" color={tones.you.foreground}>
          {t('safety.restricted.title')}
        </Text>
      }
      headerColor={tones.you.background}
      testID="restricted-screen">
      <View style={styles.body}>
        <PauseArt width={160} testID="restricted-art" />
        {body}
        <Button
          label={t('safety.restricted.support')}
          icon={LifeBuoy}
          variant="secondary"
          onPress={() => setSupport(true)}
          testID="restricted-support"
        />
        <Button
          label={t('safety.deletion.signOut')}
          icon={LogOut}
          variant="ghost"
          onPress={() => void endSession(api.signOut)}
          testID="restricted-sign-out"
        />
      </View>
      <SupportSheet visible={support} onClose={() => setSupport(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  body: { gap: space.lg },
  card: { gap: space.sm },
  section: { gap: space.md },
});
