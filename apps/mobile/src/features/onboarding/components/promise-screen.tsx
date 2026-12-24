import { palette, space, tone as tones } from '@heloyu/design-tokens';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { errorMessage, LegalSheet, updateAccount, useAppLanguage } from '@/features/auth/public';
import { afterOnboardingHref } from '@/features/campus';
import { prepareOwnerPage } from '@/features/questions';
import { api } from '@/lib/api';
import { Button, Card, Checkbox, IconButton, Text, Toggle } from '@/ui';
import { Eye, Flag, MessagesSquare, Shield, Sparkles } from '@/ui/icons';

import { ONBOARDING_KEY, useOnboarding } from '../data';

import { OnboardingFrame } from './onboarding-frame';

/** V3 p. 7: the promise, optional Spark, and the 18+ confirmation that opens Heloyu. */
export function PromiseScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const language = useAppLanguage();
  const client = useQueryClient();
  const state = useOnboarding();
  const rules = useQuery({
    queryKey: ['legal', 'community_rules', language],
    queryFn: () => api.legal('community_rules', language),
  });
  const [spark, setSpark] = useState<boolean | null>(null);
  const [adult, setAdult] = useState(false);
  const [adultError, setAdultError] = useState<string | undefined>();
  const [reading, setReading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sparkOn = spark ?? state.data?.spark ?? false;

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
      const account = await api.completeOnboarding({
        adult_attestation: true,
        community_rules_version: rules.data.version,
        spark: sparkOn,
      });
      client.removeQueries({ queryKey: ONBOARDING_KEY });
      updateAccount(account);
      prepareOwnerPage(client, language);
      router.replace(await afterOnboardingHref());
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
          <Button
            label={t('onboarding.promise.rules')}
            variant="ghost"
            icon={Flag}
            onPress={() => setReading(true)}
            testID="promise-rules"
          />
          <Button
            label={t('onboarding.promise.enter')}
            chevron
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
      <Card tone="aiSoft" tail="bottomStart">
        <View style={styles.row}>
          <IconButton icon={Sparkles} tone="ai" accessible={false} accessibilityLabel="" />
          <View style={styles.grow}>
            <Text variant="bodyStrong">{t('onboarding.promise.sparkTitle')}</Text>
            <Text variant="note" color={palette.dusk}>
              {t('onboarding.promise.sparkBody')}
            </Text>
          </View>
          <Toggle
            accessibilityLabel={`${t('onboarding.promise.sparkTitle')}. ${t('onboarding.promise.sparkBody')}`}
            value={sparkOn}
            onValueChange={setSpark}
            testID="promise-spark"
          />
        </View>
      </Card>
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
  footer: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: space.sm },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  grow: { flex: 1 },
});
