import { space, tone as tones } from '@heloyu/design-tokens';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { errorMessage, LegalSheet, useAppLanguage } from '@/features/auth/public';
import { AiDetails } from '@/features/ai-profile';

import { api } from '@/lib/api';
import { Button, Card, Checkbox, IconButton, Text, Sheet } from '@/ui';
import { Eye, Flag, MessagesSquare, Shield } from '@/ui/icons';

import { ONBOARDING_KEY } from '../data';

import { OnboardingFrame } from './onboarding-frame';

/** V3 p. 7: the promise, 18+ confirmation and mandatory processing notice. */
export function PromiseScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const language = useAppLanguage();
  const client = useQueryClient();

  const rules = useQuery({
    queryKey: ['legal', 'community_rules', language],
    queryFn: () => api.legal('community_rules', language),
  });
  const [details, setDetails] = useState(false);
  const [adult, setAdult] = useState(false);
  const [adultError, setAdultError] = useState<string | undefined>();
  const [reading, setReading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function enter() {
    if (!adult) {
      setAdultError(t('onboarding.promise.adultRequired'));
      return;
    }
    if (!rules.data) return;
    setAdultError(undefined);
    setError(null);
    setBusy(true);
    try {
      const state = await api.agreeOnboarding({
        adult_attestation: true,
        community_rules_version: rules.data.version,
        notice_version: 'introductions-2',
      });
      client.setQueryData(ONBOARDING_KEY, state);
      client.removeQueries({ queryKey: ['questions'] });
      router.replace('/onboarding/questions');
    } catch (caught) {
      setError(errorMessage(caught, t));
    } finally {
      setBusy(false);
    }
  }

  const promises = [
    { key: 'invisible', tone: 'ink', icon: Eye, iconTone: 'you', text: tones.ink.foreground },
    {
      key: 'twoYeses',
      tone: 'partner',
      icon: MessagesSquare,
      iconTone: 'surface',
      text: tones.partner.foreground,
    },
    { key: 'leave', tone: 'sun', icon: Shield, iconTone: 'ink', text: tones.sun.foreground },
  ] as const;

  return (
    <OnboardingFrame
      step="promise"
      title={t('onboarding.promise.title')}
      error={error}
      testID="onboarding-promise"
      footer={
        <View style={styles.footer}>
          <Text variant="note" testID="promise-notice">
            {t('aiProfile.choice.notice')}
          </Text>
          <Button
            variant="ghost"
            label={t('aiProfile.choice.details')}
            testID="promise-details"
            onPress={() => setDetails(true)}
          />
          <Button
            label={t('aiProfile.choice.yes')}
            fullWidth
            size="lg"
            loading={busy}
            disabled={!rules.data}
            onPress={() => void enter()}
            testID="promise-enter"
          />
        </View>
      }>
      {promises.map(({ key, tone, icon, iconTone, text }) => (
        <Card key={key} tone={tone} tail="bottomStart" testID={`promise-${key}`}>
          <View style={styles.row}>
            <IconButton icon={icon} tone={iconTone} accessible={false} accessibilityLabel="" />
            <Text variant="headline" color={text} style={styles.grow}>
              {t(`onboarding.promise.${key}`)}
            </Text>
          </View>
        </Card>
      ))}
      <Button
        label={t('onboarding.promise.rules')}
        variant="ghost"
        icon={Flag}
        onPress={() => setReading(true)}
        testID="promise-rules"
      />
      <Sheet
        visible={details}
        onClose={() => setDetails(false)}
        title={t('aiProfile.choice.details')}
        testID="promise-details-sheet">
        <AiDetails />
      </Sheet>
      <Checkbox
        checked={adult}
        onChange={(value) => {
          setAdult(value);
          if (value) setAdultError(undefined);
        }}
        label={t('onboarding.promise.adult')}
        error={adultError}
        testID="promise-adult"
      />
      <LegalSheet kind={reading ? 'community_rules' : null} onClose={() => setReading(false)} />
    </OnboardingFrame>
  );
}

const styles = StyleSheet.create({
  footer: { flex: 1, gap: space.xs },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  grow: { flex: 1 },
});
