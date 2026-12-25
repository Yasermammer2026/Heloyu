import type { FormatState, MatchFormat } from '@heloyu/api-client';
import { color, radius, space } from '@heloyu/design-tokens';
import { Redirect, useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { useOnboarding } from '@/features/onboarding';
import { useMyProfile } from '@/features/profile';
import {
  Button,
  IconButton,
  PersonBubble,
  Screen,
  ScreenState,
  Segmented,
  Sheet,
  Skeleton,
  Text,
  WaitingRings,
  useIsOffline,
} from '@/ui';
import { ChevronLeft } from '@/ui/icons';

import { useChangeMatching, useChooseFormat, useMatching } from '../data';

/** Finding your people (V3 p. 10, simplified per brief 5.1.2): one hero, one status line that is always
 * true, one quiet "Tune". No dots pretending to be people, no invented time. */
export function FindingScreen() {
  const params = useLocalSearchParams<{ format?: string }>();
  const { t } = useTranslation();
  const router = useRouter();
  const matching = useMatching();
  const change = useChangeMatching();
  const choose = useChooseFormat();
  const onboarding = useOnboarding();
  const profile = useMyProfile();
  const offline = useIsOffline();
  const [tuning, setTuning] = useState(false);
  const chosen = (matching.data?.formats ?? []).filter((state) => state.chosen);
  const initial =
    (params.format === 'circle' || params.format === 'partner' ? params.format : chosen[0]?.format) ??
    'partner';
  const [format, setFormat] = useState<MatchFormat>(initial);
  const back = () => (router.canGoBack() ? router.back() : router.replace('/home'));

  if (matching.isPending) {
    return (
      <Screen testID="finding-loading">
        <Skeleton height={320} radius={radius.full} />
      </Screen>
    );
  }
  if (matching.isError) {
    return (
      <Screen scroll={false} testID="finding-screen">
        <ScreenState kind="error" onRetry={() => void matching.refetch()} />
      </Screen>
    );
  }
  const state: FormatState | undefined = matching.data.formats.find((entry) => entry.format === format);
  if (state?.introduction) return <Redirect href={`/introduction/${state.introduction.id}`} />;
  const looking = state?.state === 'waiting';
  const paused = state?.state === 'paused';
  const act = (action: 'start' | 'pause' | 'resume' | 'cancel') => change.mutate({ format, action });
  // Not one of your formats yet: starting adds it to your preferences first (you chose it here).
  const start = () =>
    state?.chosen || !onboarding.data ? act('start') : choose.mutate({ format, onboarding: onboarding.data });
  const failed = change.isError || choose.isError;
  const name = profile.data?.display_name ?? '·';

  // A partner with no place left (no break, or the cap, CIR-10): say so calmly and offer no search.
  const noPlace = !looking && !paused && state?.room_for_another === false;
  const needsLanguage =
    format === 'partner' &&
    !looking &&
    !paused &&
    onboarding.data &&
    !Object.values(onboarding.data.languages.spoken_levels ?? {}).some((level) =>
      ['native', 'c1', 'c2'].includes(level),
    );
  let status = t('people.finding.idle');
  if (noPlace)
    status =
      format === 'circle'
        ? t('people.finding.circleMax', { count: matching.data.circle_limit })
        : state.at_cap
          ? t('people.finding.atCap')
          : t('people.finding.partnerBreakLimit', { count: matching.data.partner_limit });
  else if (needsLanguage) status = t('onboarding.languages.tryCircle');
  else if (offline) status = t('people.finding.offline');
  else if (paused) status = t('people.finding.paused');
  else if (looking && format === 'circle') status = t('people.finding.exchange');
  else if (looking && state.nobody_fits) status = t('people.finding.nobody');
  else if (looking) status = t('people.finding.looking');

  return (
    <Screen
      testID="finding-screen"
      footer={
        <View style={styles.footer}>
          {noPlace ? null : needsLanguage ? (
            <Button
              label={t('people.finding.startCircle')}
              onPress={() => setFormat('circle')}
              testID="finding-try-circle"
            />
          ) : !looking && !paused ? (
            <Button
              label={format === 'circle' ? t('people.finding.startCircle') : t('people.finding.startPartner')}
              variant="you"
              size="lg"
              fullWidth
              loading={change.isPending || choose.isPending}
              disabled={!matching.data.available || (!state?.chosen && !onboarding.data?.preferences)}
              onPress={start}
              testID="finding-start"
            />
          ) : paused ? (
            <Button
              label={t('people.finding.resume')}
              variant="you"
              size="lg"
              fullWidth
              loading={change.isPending}
              onPress={() => act('resume')}
              testID="finding-resume"
            />
          ) : (
            <Button
              label={t('people.finding.tune')}
              variant="secondary"
              fullWidth
              onPress={() => setTuning(true)}
              testID="finding-tune"
            />
          )}
        </View>
      }>
      <View style={styles.top}>
        <IconButton
          icon={ChevronLeft}
          accessibilityLabel={t('ui.back')}
          onPress={back}
          mirrored
          testID="finding-back"
        />
      </View>
      <Segmented
        options={matching.data.formats.map((entry) => ({
          value: entry.format,
          label: t(`people.finding.format.${entry.format}`),
        }))}
        value={format}
        onChange={setFormat}
        label={t('people.finding.formatLabel')}
        testID="finding-format"
      />
      <View style={styles.hero}>
        <WaitingRings active={looking && !offline} size={300} testID="finding-rings">
          <PersonBubble name={name} tone="you" size={120} decorative />
        </WaitingRings>
      </View>
      <Text variant="display" align="center" accessibilityRole="header">
        {format === 'circle' ? t('people.finding.titleCircle') : t('people.finding.title')}
      </Text>
      <Text tone="muted" align="center" accessibilityLiveRegion="polite" testID="finding-status">
        {status}
      </Text>
      {format === 'circle' && looking && state.backup_available ? (
        <Text align="center">{t('people.finding.backup')}</Text>
      ) : null}
      {format === 'circle' && state?.exchange_only ? (
        <Button
          testID="allow-backup"
          label={t('people.finding.allow')}
          onPress={() => change.mutate({ format, action: 'allow' })}
        />
      ) : null}
      {failed ? (
        <Text tone="danger" align="center" accessibilityRole="alert" testID="finding-error">
          {t('people.failed')}
        </Text>
      ) : null}
      {looking && state.nobody_fits ? (
        <View style={styles.suggestions} testID="finding-suggestions">
          {state.suggestions.slice(0, 2).map((suggestion) => (
            <Button
              key={suggestion}
              label={t(`people.finding.suggestion.${suggestion}`)}
              variant="secondary"
              onPress={() =>
                suggestion === 'other_format'
                  ? setFormat(format === 'partner' ? 'circle' : 'partner')
                  : suggestion === 'widen_scope'
                    ? router.push('/profile?sheet=scope')
                    : router.push('/profile')
              }
              testID={`finding-suggestion-${suggestion}`}
            />
          ))}
        </View>
      ) : null}
      <Sheet
        visible={tuning}
        onClose={() => setTuning(false)}
        title={t('people.finding.tuneTitle')}
        testID="finding-tune-sheet">
        <Button
          label={t('people.finding.tuneMore')}
          variant="secondary"
          fullWidth
          onPress={() => {
            setTuning(false);
            router.push('/profile');
          }}
          testID="finding-tune-preferences"
        />
        <Button
          label={t('people.finding.pause')}
          variant="secondary"
          fullWidth
          onPress={() => {
            setTuning(false);
            act('pause');
          }}
          testID="finding-pause"
        />
        <Button
          label={t('people.finding.stop')}
          variant="ghost"
          fullWidth
          onPress={() => {
            setTuning(false);
            act('cancel');
          }}
          testID="finding-stop"
        />
      </Sheet>
    </Screen>
  );
}

const styles = StyleSheet.create({
  top: { flexDirection: 'row', marginStart: -space.sm },
  hero: { alignItems: 'center', paddingVertical: space.xl },
  suggestions: { gap: space.sm, paddingTop: space.sm },
  footer: { gap: space.sm, backgroundColor: color.background },
});
