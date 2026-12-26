import type { Answer, Question, QuestionCode } from '@heloyu/api-client';
import { color, radius, space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { useMatching } from '@/features/introductions/data';
import { AiSuggestions } from '@/features/ai-profile';
import { BidiText, Button, IconButton, Screen, ScreenState, Text } from '@/ui';
import { ChevronLeft, EyeOff, Pencil, Trash } from '@/ui/icons';

import { answerOf, questionsDone, useQuestions, useRemoveAnswer, useSaveAnswer } from '../data';
import { answerText } from './questions-screen';

/** The sentence each answer completes, in reading order (brief §5.3.3: a summary, not a settings table). */
const LEADS: Record<QuestionCode, string> = {
  about_you: 'questions.how.youAre',
  talk_style: 'questions.how.talkStyle',
  enjoy_talking: 'questions.how.youEnjoy',
  partner_qualities: 'questions.how.youWant',
  motivation: 'questions.how.motivation',
  frequency: 'questions.how.frequency',
};

type Removed = { question: Question; answer: Answer };

/**
 * "How we match you" (ACC-14): everything matching uses from the questions, in plain sentences. Tap a
 * line to change it; remove it with undo. Only the person sees this page.
 */
export function HowWeMatchScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const state = useQuestions();
  const matching = useMatching();
  const remove = useRemoveAnswer();
  const restore = useSaveAnswer();
  const [removed, setRemoved] = useState<Removed | null>(null);

  if (!state.data) {
    return (
      <Screen scroll={false} testID="how-we-match">
        {state.isError ? (
          <ScreenState kind="error" title={t('questions.how.load')} onRetry={() => void state.refetch()} />
        ) : (
          <ScreenState kind="loading" />
        )}
      </Screen>
    );
  }
  const data = state.data;
  const done = questionsDone(data);

  const onRemove = async (question: Question, answer: Answer) => {
    await remove.mutateAsync({ code: question.code, revision: answer.revision });
    setRemoved({ question, answer });
  };
  const onUndo = async () => {
    if (!removed) return;
    const { question, answer } = removed;
    setRemoved(null);
    await restore.mutateAsync({
      code: question.code,
      body: {
        state: answer.state,
        ...(question.kind === 'text' ? { text: answer.text } : { choices: answer.choices }),
        revision: 0,
      },
    });
  };

  return (
    <Screen testID="how-we-match">
      {router.canGoBack() ? (
        <IconButton
          icon={ChevronLeft}
          mirrored
          accessibilityLabel={t('ui.back')}
          onPress={() => router.back()}
          testID="how-back"
        />
      ) : null}
      <Text variant="display" accessibilityRole="header">
        {t('questions.how.title')}
      </Text>
      {matching.data ? (
        <Text testID="how-partner-limit">
          {t('people.finding.limit', { count: matching.data.partner_limit })}
        </Text>
      ) : null}
      {matching.data ? (
        <Text>{t('people.finding.circleHow', { count: matching.data.circle_limit })}</Text>
      ) : null}
      <View style={styles.private} testID="how-only-you">
        <EyeOff color={color.text} size={18} />
        <Text variant="label">{t('questions.how.onlyYou')}</Text>
      </View>
      <Text tone="muted">{t('questions.how.intro')}</Text>

      {data.questions.map((question) => {
        const answer = answerOf(data, question.code);
        const final = answer && answer.state !== 'draft' ? answer : undefined;
        const lead = t(LEADS[question.code]);
        return (
          <View key={question.code} style={styles.line} testID={`how-line-${question.code}`}>
            <View style={styles.words}>
              <Text variant="note" tone="muted">
                {question.prompt ?? lead}
              </Text>
              {final ? (
                <BidiText text={answerText(question, final, t)} variant="body" weight={500} />
              ) : (
                <Text tone="muted">{t('questions.how.missing')}</Text>
              )}
            </View>
            <IconButton
              icon={Pencil}
              accessibilityLabel={t('questions.how.edit', { line: lead })}
              onPress={() => router.push({ pathname: '/questions', params: { only: question.code } })}
              testID={`how-edit-${question.code}`}
            />
            {final && question.code !== 'motivation' ? (
              <IconButton
                icon={Trash}
                accessibilityLabel={t('questions.how.remove', { line: lead })}
                onPress={() => void onRemove(question, final)}
                testID={`how-remove-${question.code}`}
              />
            ) : null}
          </View>
        );
      })}

      {removed ? (
        <View style={styles.undo} accessibilityLiveRegion="polite" testID="how-removed">
          <Text variant="note" style={styles.flex}>
            {t('questions.how.removed')}
          </Text>
          <Button
            label={t('questions.how.undo')}
            variant="ghost"
            onPress={() => void onUndo()}
            testID="how-undo"
          />
        </View>
      ) : null}

      <AiSuggestions />

      <Text variant="note" tone="muted" testID="how-readiness">
        {done ? t('questions.how.ready') : t('questions.how.notReady')}
      </Text>
      {!done ? (
        <Button
          label={t('questions.how.answerRest')}
          onPress={() => router.push('/questions')}
          testID="how-answer-rest"
        />
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  private: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    alignSelf: 'flex-start',
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    borderRadius: radius.full,
    backgroundColor: color.youSurface,
  },
  line: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.xs,
    paddingVertical: space.sm,
    borderBottomWidth: 1,
    borderBottomColor: color.border,
  },
  words: { flex: 1, gap: space.xxs },
  undo: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    padding: space.md,
    borderRadius: radius.md,
    backgroundColor: color.highlightSurface,
  },
  flex: { flex: 1 },
});
