import type { Introduction, Person } from '@heloyu/api-client';
import { ApiError } from '@heloyu/api-client';
import { color, radius, space } from '@heloyu/design-tokens';
import { useQuery } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { useAppLanguage } from '@/features/auth/use-language';
import { useOnboarding } from '@/features/onboarding';
import { PublishedProfile, PersonLines, useMyProfile } from '@/features/profile';
import { PersonSheet } from '@/features/safety';
import { languageLabel } from '@/lib/language-label';
import { api } from '@/lib/api';
import {
  Button,
  ChoicePair,
  CircleSeats,
  HelloBubble,
  IconButton,
  PairHero,
  Screen,
  ScreenState,
  Skeleton,
  Text,
  type Seat,
} from '@/ui';
import { ChevronLeft, Shield } from '@/ui/icons';

import { useMatching, useChangeMatching, useAnswer, useIntroduction, useIntroductionPhoto } from '../data';
import { useNow } from '../clock';
import { factLines, isolated, myLanguages, nameOf, timeLeft, toneFor } from '../people';

/** Introduction (V3 p. 11, brief 5.3.6) and, when both said yes, "It's a yes" (5.3.7). */
export function IntroductionScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useTranslation();
  const router = useRouter();
  const introduction = useIntroduction(id ?? '');
  const back = () => (router.canGoBack() ? router.back() : router.replace('/home'));

  if (introduction.isPending) {
    return (
      <Screen testID="introduction-loading">
        <Skeleton height={260} radius={radius.lg} />
        <Skeleton width="80%" height={36} />
        <Skeleton height={96} radius={radius.lg} />
      </Screen>
    );
  }
  if (introduction.isError) {
    const gone = introduction.error instanceof ApiError && introduction.error.status === 404;
    return (
      <Screen scroll={false} testID="introduction-screen">
        {gone ? (
          <Ended text={t('people.introduction.gone')} onBack={back} testID="introduction-gone" />
        ) : (
          <ScreenState kind="error" onRetry={() => void introduction.refetch()} />
        )}
      </Screen>
    );
  }
  return <IntroductionBody introduction={introduction.data} onBack={back} />;
}

function IntroductionBody({ introduction, onBack }: { introduction: Introduction; onBack: () => void }) {
  const { t } = useTranslation();
  const router = useRouter();
  const answer = useAnswer(introduction.id);
  const me = useMyProfile();
  const [shield, setShield] = useState(false);
  const now = useNow();
  const myName = me.data?.display_name ?? t('people.home.greetingNoName');
  const openRoom = () => introduction.room_id && router.replace(`/room/${introduction.room_id}`);

  if (introduction.state === 'accepted' && introduction.room_id) {
    return <ItsAYes introduction={introduction} myName={myName} onOpen={openRoom} />;
  }
  if (introduction.state === 'expired')
    return <Ended text={t('people.introduction.expired')} onBack={onBack} testID="introduction-expired" />;
  if (introduction.state === 'declined' && introduction.my_response === 'declined')
    return <Ended text={t('people.introduction.declined')} onBack={onBack} testID="introduction-declined" />;
  if (introduction.state !== 'offered')
    return <Ended text={t('people.introduction.gone')} onBack={onBack} testID="introduction-gone" />;

  const them = introduction.people[0] ?? null;
  const waiting = introduction.my_response === 'accepted';
  const circle = introduction.format === 'circle';
  return (
    <Screen
      testID="introduction-screen"
      headerColor={circle ? color.background : color.partner}
      header={
        <View style={styles.headerRow}>
          <IconButton
            icon={ChevronLeft}
            accessibilityLabel={t('ui.back')}
            onPress={onBack}
            tone={circle ? 'plain' : 'partner'}
            mirrored
            testID="introduction-back"
          />
          {them ? (
            <IconButton
              icon={Shield}
              accessibilityLabel={t('people.introduction.safety')}
              onPress={() => setShield(true)}
              tone={circle ? 'plain' : 'partner'}
              testID="introduction-shield"
            />
          ) : null}
        </View>
      }
      footer={
        waiting ? (
          <View style={styles.footer} testID="introduction-response">
            {!circle ? (
              <View style={styles.waiting} accessibilityLiveRegion="polite" testID="introduction-waiting">
                <Text variant="headline">{t('people.introduction.waiting')}</Text>
                <Text tone="muted">{t('people.introduction.waitingBody')}</Text>
              </View>
            ) : null}
            <Button
              label={t('people.introduction.takeBack')}
              variant="secondary"
              loading={answer.isPending}
              onPress={() => answer.mutate('withdraw')}
              fullWidth
              testID="introduction-take-back"
            />
          </View>
        ) : (
          <ChoicePair
            quiet={{
              label: t('people.introduction.notNow'),
              onPress: () => answer.mutate('decline'),
              testID: 'introduction-not-now',
              disabled: answer.isPending,
            }}
            main={{
              label: t('people.introduction.sayHello'),
              onPress: () => answer.mutate('accept'),
              testID: 'introduction-say-hello',
              loading: answer.isPending && answer.variables === 'accept',
            }}
            note={timeLeft(introduction.expires_at, now, t) ?? undefined}
            testID="introduction-choices"
          />
        )
      }>
      {circle ? (
        <>
          <CircleIntro introduction={introduction} waiting={waiting} />
          {!waiting && introduction.circle_kind === 'same_language' ? (
            <Button
              testID="keep-waiting"
              label={t('people.introduction.keep')}
              disabled={answer.isPending}
              onPress={() => answer.mutate('keep')}
            />
          ) : null}
        </>
      ) : them ? (
        <PartnerIntro introduction={introduction} them={them} myName={myName} />
      ) : (
        <Ended text={t('people.introduction.gone')} onBack={onBack} testID="introduction-gone" />
      )}
      {answer.isError ? (
        <Text tone="danger" accessibilityRole="alert" testID="introduction-error">
          {t('people.failed')}
        </Text>
      ) : null}
      {them ? (
        <PersonSheet
          visible={shield}
          person={{ user_id: them.user_id, display_name: nameOf(them, '') }}
          place={{ context: 'introduction', introduction_id: introduction.id }}
          onClose={() => setShield(false)}
          onBlocked={() => router.replace('/home')}
        />
      ) : null}
    </Screen>
  );
}

function PartnerIntro({
  introduction,
  them,
  myName,
}: {
  introduction: Introduction;
  them: Person;
  myName: string;
}) {
  const { t } = useTranslation();
  const language = useAppLanguage();
  const onboarding = useOnboarding();
  const interests = useQuery({
    queryKey: ['interests', language],
    queryFn: () => api.interests(language),
    staleTime: 60 * 60_000,
  });
  const photo = useIntroductionPhoto(introduction.id, them.user_id, them.photo_shown);
  const theirName = nameOf(them, t('people.home.greetingNoName'));
  const languages = myLanguages(onboarding.data, t);
  // "You can help each other with Arabic and English", with the names, whenever the match is exact.
  const named = Boolean(languages) && introduction.facts.some((fact) => fact.kind === 'each_others_language');
  const facts = factLines(introduction.facts, t, interests.data, named);
  return (
    <View style={styles.body}>
      <View style={styles.hero} testID="introduction-hero">
        <PairHero
          me={{ name: myName, tone: 'you' }}
          them={{ name: theirName, tone: 'partner', imageUri: photo.data, test: them.test }}
          entrance="arrive"
        />
      </View>
      <Text variant="display" accessibilityRole="header" testID="introduction-heading">
        {t('people.introduction.meet', { me: isolated(myName), them: isolated(theirName) })}
      </Text>
      {named && languages ? (
        <Text tone="muted" testID="introduction-languages">
          {t('people.introduction.helpEachOther', {
            mine: isolated(languages.learning),
            theirs: isolated(languages.speaking),
          })}
        </Text>
      ) : null}
      {facts.length ? (
        <View style={styles.facts} testID="introduction-facts">
          {facts.map((line) => (
            <Text key={line} variant="bodyStrong">
              {line}
            </Text>
          ))}
        </View>
      ) : null}
      {them.approved_page && Object.keys(them.approved_page).length ? (
        <PublishedProfile sections={them.approved_page} name={theirName} />
      ) : (
        <PersonLines lines={them.lines} place="introduction" />
      )}
      {them.hello ? (
        <HelloBubble
          text={them.hello}
          author={theirName}
          tone="partner"
          size="large"
          testID="introduction-hello"
        />
      ) : null}
    </View>
  );
}

function CircleIntro({ introduction, waiting }: { introduction: Introduction; waiting: boolean }) {
  const { t } = useTranslation();
  const onboarding = useOnboarding();
  const active = onboarding.data?.languages.targets.find((entry) => entry.active)?.language;
  const status = useMatching(introduction.circle_kind === 'same_language').data?.formats.find(
    (s) => s.format === 'circle',
  );
  const target = active ? languageLabel(active, t) : '';
  const give = introduction.circle_languages?.[1] ?? '';
  const language = onboarding.data?.languages.spoken.find((item) => item.code === give);
  const seat = introduction.seat;
  const filled = seat ? (introduction.circle_members ?? 0) : (introduction.said_yes ?? 0);
  const capacity = seat ? 5 : introduction.size;
  const seats: Seat[] = Array.from({ length: capacity }, (_, index) =>
    index < filled ? { name: ' ', tone: index === 0 ? 'sun' : index === 1 ? 'sky' : 'peach' } : null,
  );
  return (
    <View style={styles.body}>
      <CircleSeats
        seats={seats}
        capacity={capacity}
        accessibilityLabel={t('people.circle.label', { count: filled })}
        testID="introduction-seats"
      />
      <Text variant="display" accessibilityRole="header" testID="introduction-heading">
        {seat
          ? t('people.introduction.seat')
          : t('people.introduction.meetCircle', { language: isolated(target) })}
      </Text>
      <Text tone="muted">
        {seat ? t('people.introduction.seatBody', { count: filled }) : t('people.introduction.forming')}
      </Text>
      {introduction.circle_kind === 'exchange' ? (
        <Text testID="exchange-terms">
          {t('people.introduction.exchange', {
            give: isolated(languageLabel(language ?? { code: give, name: give }, t)),
            get: isolated(target),
          })}
        </Text>
      ) : null}
      {introduction.circle_kind === 'same_language' ? (
        <Text testID="backup-terms">
          {introduction.immediate_backup ? t('people.introduction.immediate') + ' ' : ''}
          {t('people.introduction.backup')}
          {status?.room_for_another ? ' ' + t('people.finding.later') : ''}
        </Text>
      ) : null}
      {!seat ? (
        <Text variant="bodyStrong" accessibilityLiveRegion="polite" testID="introduction-said-yes">
          {t('people.introduction.saidYes', { count: introduction.said_yes ?? 0, total: introduction.size })}
        </Text>
      ) : null}
      {waiting ? (
        <Text tone="muted" testID="introduction-waiting">
          {t('people.introduction.waitingCircle')}
        </Text>
      ) : null}
    </View>
  );
}

function ItsAYes({
  introduction,
  myName,
  onOpen,
}: {
  introduction: Introduction;
  myName: string;
  onOpen: () => void;
}) {
  const { t } = useTranslation();
  const router = useRouter();
  const change = useChangeMatching();
  const status = useMatching(introduction.circle_kind === 'same_language').data?.formats.find(
    (s) => s.format === 'circle',
  );
  const them = introduction.people[0];
  const circle = introduction.format === 'circle';
  return (
    <Screen
      testID="its-a-yes"
      footer={
        <View testID="joined-actions" style={[styles.footer, { flexDirection: 'column' }]}>
          <Button
            label={t('people.yes.open')}
            variant="you"
            size="lg"
            onPress={onOpen}
            fullWidth
            testID="open-room"
          />
          {introduction.circle_kind === 'same_language' &&
          status?.state === 'matched' &&
          status.room_for_another ? (
            <Button
              variant="ghost"
              testID="look-exchange"
              label={t('people.finding.exchangeSearch')}
              disabled={change.isPending}
              onPress={() =>
                change.mutate(
                  { format: 'circle', action: 'start' },
                  { onSuccess: () => router.replace('/finding?format=circle') },
                )
              }
            />
          ) : null}
        </View>
      }>
      <View style={styles.yes}>
        {circle || !them ? (
          <CircleSeats
            seats={[
              { name: myName, tone: 'you' },
              ...introduction.people.map((person) => ({
                name: nameOf(person, ' '),
                tone: toneFor(person.user_id),
                test: person.test,
              })),
            ]}
            capacity={5}
            accessibilityLabel={t('people.circle.label', { count: introduction.people.length + 1 })}
            reveal
          />
        ) : (
          <PairHero
            me={{ name: myName, tone: 'you' }}
            them={{ name: nameOf(them, ' '), tone: 'partner', test: them.test }}
            entrance="together"
          />
        )}
        <Text variant="display" align="center" accessibilityRole="header" accessibilityLiveRegion="polite">
          {circle ? t('people.yes.titleCircle') : t('people.yes.title')}
        </Text>
      </View>
    </Screen>
  );
}

function Ended({ text, onBack, testID }: { text: string; onBack: () => void; testID: string }) {
  const { t } = useTranslation();
  return (
    <View style={styles.ended} testID={testID}>
      <Text variant="headline" align="center" accessibilityRole="alert">
        {text}
      </Text>
      <Button
        label={t('people.introduction.back')}
        variant="secondary"
        onPress={onBack}
        testID="introduction-back-home"
      />
    </View>
  );
}

const styles = StyleSheet.create({
  headerRow: { flexDirection: 'row', justifyContent: 'space-between', marginHorizontal: -space.sm },
  body: { gap: space.lg },
  // Up to the band's edge, no further: the scroll view clips anything pulled above its top.
  hero: {
    alignItems: 'center',
    backgroundColor: color.partner,
    marginHorizontal: -space.lg,
    borderBottomLeftRadius: radius.lg,
    borderBottomRightRadius: radius.lg,
    marginTop: -space.lg,
    paddingBottom: space.lg,
  },
  facts: { gap: space.xs },
  waiting: { gap: space.xs, paddingTop: space.sm },
  footer: { flex: 1, gap: space.sm },
  yes: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: space.xl },
  ended: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: space.lg, padding: space.lg },
});
