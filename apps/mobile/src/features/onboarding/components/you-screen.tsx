import type { Onboarding, ProfileBody } from '@heloyu/api-client';
import { color, space, tone as tones } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Keyboard, Pressable, StyleSheet, View } from 'react-native';

import { errorMessage, fieldErrors, useAppLanguage } from '@/features/auth/public';
import { api } from '@/lib/api';
import { BidiText, Button, ChatPrompt, IconButton, Text, TextField } from '@/ui';
import { Eye, Send } from '@/ui/icons';

import { CountrySheet, useCountries } from './country-sheet';
import { stepHref, useOnboarding, useSaveStep } from '../data';
import { OnboardingFrame, StepLoader } from './onboarding-frame';

type Field = 'display_name' | 'home_region' | 'days' | 'three_words';
const QUESTIONS: readonly { field: Field; key: string; max: number; optional: boolean }[] = [
  { field: 'display_name', key: 'name', max: 40, optional: false },
  { field: 'home_region', key: 'home', max: 60, optional: true },
  { field: 'days', key: 'days', max: 60, optional: true },
  { field: 'three_words', key: 'words', max: 60, optional: true },
];

/** V3 p. 5: a short chat about you. Only the name is needed; every other answer can be skipped. */
export function YouScreen() {
  const state = useOnboarding();
  return (
    <StepLoader step="you" state={state}>
      {(data) => <YouChat saved={data} />}
    </StepLoader>
  );
}

function YouChat({ saved }: { saved: Onboarding }) {
  const { t } = useTranslation();
  const router = useRouter();
  const save = useSaveStep(api.putProfile);
  const locale = useAppLanguage();
  const countries = useCountries(locale);
  const [country, setCountry] = useState(saved.profile.home_country);
  const [picking, setPicking] = useState(false);
  const countryName = countries.data?.find((c) => c.code === country)?.name ?? country;
  const [answers, setAnswers] = useState<Partial<Record<Field, string>>>(
    () =>
      Object.fromEntries(
        QUESTIONS.map(({ field }) => [field, saved.profile[field] ?? '']).filter(([, value]) => value),
      ) as Partial<Record<Field, string>>,
  );
  // Back from a later step: everything was answered, so start at the end with "That's me".
  const [current, setCurrent] = useState(
    saved.profile.display_name ? (saved.profile.home_country ? QUESTIONS.length : 1) : 0,
  );
  // The furthest question reached; editing an earlier answer returns here afterwards.
  const [reached, setReached] = useState(current);
  const [draft, setDraft] = useState('');
  const [problem, setProblem] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const target = saved.languages.targets.find((entry) => entry.active);
  const languageName = target?.language.name ?? '';
  const pillText = target
    ? t('onboarding.you.targetPill', {
        language: languageName,
        level:
          target.level === 'unknown' ? t('onboarding.languages.level.unknown') : target.level.toUpperCase(),
      })
    : '';

  const question = QUESTIONS[current];
  const label = (key: string) => t(`onboarding.you.${key}`, { language: languageName });

  function answer(value: string | null) {
    if (!question) return;
    const tidy = value?.trim() ?? '';
    if (question.field === 'home_region' && !country) {
      setProblem(t('onboarding.you.chooseCountry'));
      return;
    }
    if (!tidy && !question.optional) {
      setProblem(t('onboarding.you.nameRequired'));
      return;
    }
    setProblem(null);
    setAnswers((previous) => ({ ...previous, [question.field]: tidy }));
    setDraft('');
    const next = Math.max(current + 1, reached);
    if (QUESTIONS[next]?.field === 'home_region') Keyboard.dismiss();
    setCurrent(next);
    setReached(next);
  }

  function edit(index: number) {
    const field = QUESTIONS[index]?.field;
    if (!field) return;
    setDraft(answers[field] ?? '');
    setCurrent(index);
  }

  async function done() {
    setError(null);
    if (!country) {
      edit(1);
      return;
    }
    const body: ProfileBody = {
      home_country: country,
      display_name: answers.display_name ?? '',
      home_region: answers.home_region || null,
      days: answers.days || null,
      three_words: answers.three_words || null,
    };
    try {
      await save.mutateAsync(body);
      router.push(stepHref('rhythm'));
    } catch (caught) {
      const fields = fieldErrors(caught, t);
      const first = fields.home_country ? 1 : QUESTIONS.findIndex(({ field }) => field in fields);
      if (first >= 0) {
        edit(first);
        setProblem(fields[QUESTIONS[first]?.field ?? ''] ?? null);
      } else setError(errorMessage(caught, t));
    }
  }

  const footer = question ? (
    <View style={styles.composer} testID="you-composer">
      <View style={styles.grow}>
        <TextField
          label={label(question.key)}
          hideLabel
          placeholder={t(
            question.field === 'home_region' ? 'onboarding.you.region' : 'onboarding.you.answer',
          )}
          value={draft}
          onChangeText={setDraft}
          maxLength={question.max}
          showCount={false}
          error={problem ?? undefined}
          returnKeyType="send"
          onSubmitEditing={() => answer(draft)}
          autoFocus={question.field !== 'home_region'}
          testID="you-input"
        />
      </View>
      <View style={styles.actions}>
        {question.optional && question.field !== 'home_region' ? (
          <Button
            label={t('onboarding.you.skip')}
            variant="ghost"
            onPress={() => answer(null)}
            testID="you-skip"
          />
        ) : null}
        <IconButton
          icon={Send}
          mirrored
          tone="you"
          accessibilityLabel={t('onboarding.you.send')}
          onPress={() => answer(draft)}
          testID="you-send"
        />
      </View>
    </View>
  ) : (
    <View style={styles.doneRow}>
      <View style={styles.note}>
        <Eye size={18} color={color.textMuted} />
        <Text variant="note" tone="muted">
          {t('onboarding.you.onlyMeet')}
        </Text>
      </View>
      <Button
        label={t('onboarding.you.done')}
        chevron
        size="lg"
        loading={save.isPending}
        onPress={() => void done()}
        testID="you-done"
      />
    </View>
  );

  return (
    <OnboardingFrame step="you" error={error} footer={footer} testID="onboarding-you">
      {target ? (
        <View style={styles.pillRow}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={`${pillText}. ${t('onboarding.you.change')}`}
            onPress={() => router.back()}
            style={styles.pill}
            testID="you-change-language">
            <View style={styles.pillContent}>
              {/* The native name is its own run, so an Arabic name doesn't turn the pill right-to-left. */}
              <BidiText variant="note" color={tones.partner.foreground} text={target.language.native_name} />
              <Text variant="note" color={tones.partner.foreground}>
                {pillText}
              </Text>
              <Text variant="note" weight={700} color={tones.partner.foreground}>
                {t('onboarding.you.change')}
              </Text>
            </View>
          </Pressable>
        </View>
      ) : null}
      {QUESTIONS.slice(0, Math.min(current + 1, QUESTIONS.length)).map(({ field, key, optional }, index) => {
        const value =
          index === current
            ? undefined
            : field === 'home_region'
              ? [countryName, answers[field]].filter(Boolean).join(' · ')
              : answers[field] || undefined;
        return (
          <ChatPrompt
            key={field}
            question={label(key)}
            optional={optional && field !== 'home_region'}
            answer={value}
            onAnswerPress={value ? () => edit(index) : undefined}
            answerAccessibilityLabel={value ? t('onboarding.you.edit', { answer: value }) : undefined}
            testID={`you-${key}`}
          />
        );
      })}
      {question?.field === 'home_region' ? (
        <View style={{ gap: space.sm }}>
          <Text tone="muted">{t('onboarding.you.privateCountry')}</Text>
          <Button
            variant="secondary"
            label={countryName ?? t('onboarding.you.chooseCountry')}
            testID="you-country"
            onPress={() => setPicking(true)}
          />
        </View>
      ) : null}
      <CountrySheet
        visible={picking}
        locale={locale}
        onClose={() => setPicking(false)}
        onPick={(code) => {
          setCountry(code);
          setProblem(null);
          setPicking(false);
        }}
      />
    </OnboardingFrame>
  );
}

const styles = StyleSheet.create({
  pillRow: { flexDirection: 'row' },
  pillContent: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  pill: {
    backgroundColor: color.partner,
    borderRadius: 999,
    paddingHorizontal: space.md,
    minHeight: 36,
    justifyContent: 'center',
  },
  composer: { flex: 1, gap: space.xs },
  grow: { flexGrow: 1 },
  actions: { flexDirection: 'row', justifyContent: 'flex-end', alignItems: 'center', gap: space.sm },
  doneRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: space.md,
    flexWrap: 'wrap',
  },
  note: { flexDirection: 'row', alignItems: 'center', gap: space.xs, flexShrink: 1 },
});
