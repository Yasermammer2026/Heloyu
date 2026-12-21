import { color, radius, space, tone as tones } from '@heloyu/design-tokens';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { api } from '@/lib/api';
import { BidiText, Button, CodeField, Screen, Text } from '@/ui';

import { CAMPUS_KEY, pendingCampus } from '../data';
import { campusError } from '../errors';
import { CampusHeader } from './campus-header';

/** The six-digit code sent to the university address. */
export function CampusCodeScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const client = useQueryClient();
  const { email = '', from } = useLocalSearchParams<{ email?: string; name?: string; from?: string }>();
  const [code, setCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const verify = useMutation({ mutationFn: (value: string) => api.verifyCampusCode(value) });
  const resend = useMutation({ mutationFn: () => api.sendCampusCode(email) });

  async function confirm() {
    setError(null);
    setNotice(null);
    try {
      const campus = await verify.mutateAsync(code);
      client.setQueryData(CAMPUS_KEY, campus);
      await pendingCampus.clearWantsCampus();
      router.replace({ pathname: '/campus/done', params: from ? { from } : {} });
    } catch (caught) {
      setError(campusError(caught, t));
    }
  }

  async function sendAgain() {
    setError(null);
    try {
      await resend.mutateAsync();
      setCode('');
      setNotice(t('campus.code.sent'));
    } catch (caught) {
      setError(campusError(caught, t));
    }
  }

  return (
    <Screen
      header={
        <CampusHeader title={t('campus.code.title')} onBack={() => router.back()} backLabel={t('ui.back')} />
      }
      headerColor={tones.sun.background}
      footer={
        <Button
          label={t('campus.code.confirm')}
          size="lg"
          fullWidth
          loading={verify.isPending}
          disabled={code.length !== 6}
          onPress={() => void confirm()}
          testID="campus-confirm"
        />
      }
      testID="campus-code-screen">
      <Text>{t('campus.code.body')}</Text>
      <View style={styles.address}>
        <BidiText text={email} weight={700} testID="campus-code-email" />
      </View>
      <CodeField
        label={t('campus.code.label')}
        value={code}
        onChangeText={(value) => {
          setCode(value.replace(/\D/g, '').slice(0, 6));
          setError(null);
        }}
        textContentType="oneTimeCode"
        autoComplete="one-time-code"
        error={error ?? undefined}
        testID="campus-code"
      />
      {notice ? (
        <Text tone="muted" accessibilityLiveRegion="polite" testID="campus-code-notice">
          {notice}
        </Text>
      ) : null}
      <View style={styles.links}>
        <Button
          label={t('campus.code.resend')}
          variant="ghost"
          loading={resend.isPending}
          onPress={() => void sendAgain()}
          testID="campus-resend"
        />
        <Button
          label={t('campus.code.otherEmail')}
          variant="ghost"
          onPress={() => router.back()}
          testID="campus-other-email"
        />
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  // The address on its own quiet line, so a long one never breaks the sentence above it.
  address: {
    alignSelf: 'flex-start',
    maxWidth: '100%',
    backgroundColor: color.surfaceMuted,
    borderRadius: radius.md,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
  },
  links: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
});
