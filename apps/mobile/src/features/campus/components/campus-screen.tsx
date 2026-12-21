import { color, space, tone as tones } from '@heloyu/design-tokens';
import { useMutation } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { api } from '@/lib/api';
import { Button, Screen, Text, TextField } from '@/ui';

import { useCampus, useUniversityMatch } from '../data';
import { campusError } from '../errors';
import { CampusHeader } from './campus-header';

/** Where Campus was opened from: after onboarding (continue to home) or from a step (go back to it). */
export function useCampusReturn() {
  const router = useRouter();
  const { from } = useLocalSearchParams<{ from?: string }>();
  return {
    from,
    finish: () => (from === 'step' ? router.dismissTo('/onboarding/rhythm') : router.replace('/home')),
  };
}

/** V3 p. 8: optional university e-mail, recognised as typed, then a code. */
export function CampusScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const { from, finish } = useCampusReturn();
  const campus = useCampus();
  const [email, setEmail] = useState('');
  const [error, setError] = useState<string | null>(null);
  const match = useUniversityMatch(email);
  const send = useMutation({ mutationFn: (address: string) => api.sendCampusCode(address) });

  const invitedBy = campus.data?.invite?.university;
  const university = match.data ?? invitedBy;
  const title = university ? t('campus.title', { name: university.short_name }) : t('campus.titleGeneric');
  const badge = invitedBy ? t('campus.invited', { name: invitedBy.short_name }) : t('campus.optional');

  async function submit() {
    setError(null);
    try {
      const sent = await send.mutateAsync(email.trim());
      router.push({
        pathname: '/campus/code',
        params: { email: email.trim(), name: sent.university.name, ...(from ? { from } : {}) },
      });
    } catch (caught) {
      setError(campusError(caught, t));
    }
  }

  const footer = (
    <View style={styles.footer}>
      <Button
        label={t('campus.send')}
        size="lg"
        fullWidth
        loading={send.isPending}
        disabled={!email.trim()}
        onPress={() => void submit()}
        testID="campus-send"
      />
      <Pressable
        accessibilityRole="button"
        onPress={finish}
        style={styles.skip}
        hitSlop={8}
        testID="campus-skip">
        <Text variant="label" weight={700} style={styles.underline}>
          {t('campus.skip')}
        </Text>
      </Pressable>
    </View>
  );

  return (
    <Screen
      header={
        <CampusHeader
          title={title}
          badge={badge}
          onBack={router.canGoBack() ? () => router.back() : undefined}
          backLabel={t('ui.back')}
        />
      }
      headerColor={tones.sun.background}
      footer={footer}
      testID="campus-screen">
      <TextField
        label={t('campus.label')}
        placeholder={t('campus.placeholder')}
        value={email}
        onChangeText={(value) => {
          setEmail(value);
          setError(null);
        }}
        keyboardType="email-address"
        autoCapitalize="none"
        autoCorrect={false}
        autoComplete="email"
        textContentType="emailAddress"
        error={error ?? undefined}
        testID="campus-email"
      />
      {match.data ? (
        <View style={styles.row} accessibilityLiveRegion="polite" testID="campus-match">
          <View style={styles.dot} />
          <Text variant="label" weight={700} color={color.partner}>
            {match.data.city
              ? t('campus.recognised', { name: match.data.name, city: match.data.city })
              : t('campus.recognisedNoCity', { name: match.data.name })}
          </Text>
        </View>
      ) : match.isError ? (
        <Text tone="muted" accessibilityLiveRegion="polite" testID="campus-unknown">
          {t('campus.unknown')}
        </Text>
      ) : null}
      <Text variant="note" tone="muted">
        {t('campus.note')}
      </Text>
    </Screen>
  );
}

const styles = StyleSheet.create({
  footer: { flex: 1, gap: space.md, alignItems: 'center' },
  skip: { minHeight: 48, justifyContent: 'center' },
  underline: { textDecorationLine: 'underline' },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  dot: { width: 10, height: 10, borderRadius: 5, backgroundColor: color.partner },
});
