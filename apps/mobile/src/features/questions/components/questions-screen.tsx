import { ApiError, type Answer, type Question, type QuestionCode, type Questions } from '@heloyu/api-client';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Sparkles } from '@/ui/icons';
import { color, radius, motion, space } from '@heloyu/design-tokens';
import { Redirect, useRouter } from 'expo-router';
import type { TFunction } from 'i18next';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Animated, StyleSheet, View } from 'react-native';

import { api } from '@/lib/api';
import { AiChoiceScreen } from '@/features/ai-profile';
import { afterOnboardingHref } from '@/features/campus';
import { updateAccount, useAppLanguage, useSession } from '@/features/auth/public';
import {
  Button,
  Chip,
  ChipGroup,
  ChoicePair,
  HelloBubble,
  ProgressLine,
  Screen,
  ScreenState,
  Text,
  TextField,
  useReduceMotionSetting,
} from '@/ui';

import {
  QUESTIONS_KEY,
  questionsDone,
  answerOf,
  prepareOwnerPage,
  useQuestions,
  useSaveAnswer,
} from '../data';
import { forgetOnPhone, keepOnPhone, keptOnPhone } from '../local-drafts';

export type QuestionsScreenProps = {
  /** In onboarding the flow activates after the last answer; otherwise it returns to where it was opened. */
  mode: 'onboarding' | 'standalone';
  /** Edit just this one (from "How we match you"). */
  only?: QuestionCode;
};

type Status = 'saved' | 'kept' | 'failed' | 'changed' | null;

const DRAFT_DELAY_MS = 900;

/** Where to start: the asked-for question, else the first one without a final answer. */
function startIndex(data: Questions, only?: QuestionCode): number {
  if (only)
    return Math.max(
      0,
      data.questions.findIndex((question) => question.code === only),
    );
  const index = data.questions.findIndex((question) => {
    const answer = answerOf(data, question.code);
    return !answer || answer.state === 'draft';
  });
  return index === -1 ? 0 : index;
}

/**
 * The questions about you (brief §5.3.1): one at a time, as a conversation. The question is the heading,
 * the previous answer sits above it as a quieter bubble, three example answers help start, and "Not sure
 * yet" is a calm, equal choice. Text is saved as a draft while typing, so leaving loses nothing; without a
 * connection it is kept on this phone; a change made on another device is shown, never overwritten.
 */
export function QuestionsScreen({ mode, only }: QuestionsScreenProps) {
  const { t } = useTranslation();
  const router = useRouter();
  const state = useQuestions();
  const client = useQueryClient();
  const language = useAppLanguage();
  const [start, setStart] = useState<{ index: number; resumed: boolean } | null>(null);

  // Decided once, when the answers first arrive (a later refetch must not move the person).
  if (state.data && start === null) {
    setStart({ index: startIndex(state.data, only), resumed: !only && state.data.answers.length > 0 });
  }

  if (!state.data || start === null) {
    return (
      <Screen scroll={false} testID="questions-screen">
        {state.isError ? (
          <ScreenState kind="error" title={t('questions.how.load')} onRetry={() => void state.refetch()} />
        ) : (
          <ScreenState kind="loading" />
        )}
      </Screen>
    );
  }

  if (state.data.notice_accepted === false) {
    if (mode === 'onboarding') return <Redirect href="/onboarding/promise" />;
    return <AiChoiceScreen onAccepted={() => void state.refetch()} />;
  }
  if (mode === 'onboarding' && questionsDone(state.data)) return <Activation />;
  const finish = () => {
    if (mode === 'onboarding') {
      void state.refetch();
      return;
    }
    prepareOwnerPage(client, language);
    if (router.canGoBack()) router.back();
    else router.replace('/how-we-match');
  };
  return (
    <Flow
      data={state.data}
      initialIndex={start.index}
      resumed={start.resumed}
      only={only}
      onFinish={finish}
      onBack={() => router.back()}
      refetch={async () => (await state.refetch()).data}
    />
  );
}

type FlowProps = {
  data: Questions;
  initialIndex: number;
  resumed: boolean;
  only?: QuestionCode;
  onFinish: () => void;
  onBack: () => void;
  refetch: () => Promise<Questions | undefined>;
};

function Flow({ data, initialIndex, resumed, only, onFinish, onBack, refetch }: FlowProps) {
  const [exampleFor, setExampleFor] = useState<QuestionCode | null>(null);
  const [index, setIndex] = useState(initialIndex);
  const question = data.questions[index];
  const previous = index > 0 && !only ? data.questions[index - 1] : undefined;
  const previousAnswer = previous ? answerOf(data, previous.code) : undefined;
  const client = useQueryClient();
  const next = question;
  const pending =
    data.notice_accepted && next?.kind === 'text' && !next.prompt && !answerOf(data, next.code)
      ? next.code
      : null;
  useEffect(() => {
    if (!pending) return;
    let active = true;
    void api
      .prepareQuestion(pending, 'show')
      .then((result) => {
        if (!active) return;
        client.setQueryData<Questions>(QUESTIONS_KEY, (old) =>
          old?.notice_accepted ? { ...old, questions: result.questions } : old,
        );
      })
      .catch(() => {
        /* The current reviewed wording stays available. */
      });
    return () => {
      active = false;
    };
  }, [client, pending]);
  if (!question) return null;
  const last = only !== undefined || index === data.questions.length - 1;
  const advance = () => {
    if (last) onFinish();
    else setIndex(index + 1);
  };
  return (
    <Step
      key={question.code}
      question={question}
      canAsk={!exampleFor && !data.questions.some((q) => q.followup)}
      requestExample={() => setExampleFor(question.code)}
      showExample={exampleFor === question.code}
      answer={answerOf(data, question.code)}
      total={data.questions.length}
      position={index + 1}
      welcome={resumed && index === initialIndex}
      intro={index === 0 && data.answers.length === 0 && !only}
      previous={previous && previousAnswer ? { question: previous, answer: previousAnswer } : undefined}
      last={last}
      onDone={advance}
      onBack={index > 0 && !only ? () => setIndex(index - 1) : onBack}
      refetch={refetch}
    />
  );
}

type StepProps = {
  canAsk: boolean;
  requestExample: () => void;
  showExample: boolean;
  question: Question;
  answer: Answer | undefined;
  total: number;
  position: number;
  welcome: boolean;
  intro: boolean;
  previous?: { question: Question; answer: Answer };
  last: boolean;
  onDone: () => void;
  onBack: () => void;
  refetch: () => Promise<Questions | undefined>;
};

function Step({
  canAsk,
  requestExample,
  showExample,
  question,
  answer,
  total,
  position,
  welcome,
  intro,
  previous,
  last,
  onDone,
  onBack,
  refetch,
}: StepProps) {
  const { t } = useTranslation();
  const accountId = useSession((session) => session.account?.id ?? 'anonymous');
  const save = useSaveAnswer();
  const code = question.code;
  const why = code === 'motivation';
  const [shown, setShown] = useState<string | null>(null);
  const [picked, setPicked] = useState<number>();
  const starters = question.source === 'ai' ? (question.starters ?? []) : [];
  const examples =
    question.source === 'ai'
      ? starters
      : question.kind === 'text'
        ? (t(`questions.items.${code}.examples`, { returnObjects: true }) as string[])
        : [];
  const stem = (value: string) =>
    value
      .normalize('NFKC')
      .trim()
      .toLowerCase()
      .replace(/[. …]+$/u, '');
  const title = shown ?? question.prompt ?? t(`questions.items.${code}.question`);
  async function changePrompt(action: 'swap' | 'easy') {
    setBusy(true);
    try {
      const changed = await api.prepareQuestion(code, action);
      const next = changed.questions.find((q) => q.code === code);
      await refetch();
      if (next?.prompt && next.prompt !== title) {
        setShown(next.prompt);
        return true;
      }
    } catch {
      /* Keep the answer and original wording. */
    } finally {
      setBusy(false);
    }
    return false;
  }
  const kept = question.kind === 'text' ? keptOnPhone(accountId, code) : null;
  const [text, setText] = useState(kept ?? (answer?.state !== 'not_sure' ? (answer?.text ?? '') : ''));
  const [choices, setChoices] = useState<string[]>(answer?.state === 'answered' ? answer.choices : []);
  const [status, setStatus] = useState<Status>(kept !== null ? 'kept' : null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const revision = useRef(answer?.revision ?? 0);
  // Every save waits for the one before it, so each uses the revision the last one returned.
  const chain = useRef<Promise<unknown>>(Promise.resolve());
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );

  /** Sends one answer; true when the server has it. */
  function send(state: 'draft' | 'answered' | 'not_sure', value: { text?: string; choices?: string[] }) {
    const run = async (): Promise<boolean> => {
      try {
        const saved = await save.mutateAsync({
          code,
          body: {
            state,
            ...value,
            revision: revision.current,
            ...(question.kind === 'text' && question.source ? { displayed_prompt: title } : {}),
          },
        });
        revision.current = saved.revision;
        forgetOnPhone(accountId, code);
        setStatus('saved');
        return true;
      } catch (error) {
        if (error instanceof ApiError && (error.code === 'network_error' || error.code === 'timeout')) {
          if (question.kind === 'text' && value.text) keepOnPhone(accountId, code, value.text);
          setStatus('kept');
        } else if (error instanceof ApiError && error.code === 'answer_changed') {
          // Never overwrite silently: show the newer answer and continue from its revision.
          const fresh = answerOf(await refetch(), code);
          revision.current = fresh?.revision ?? 0;
          setText(fresh?.state === 'not_sure' ? '' : (fresh?.text ?? ''));
          setChoices(fresh?.state === 'answered' ? fresh.choices : []);
          forgetOnPhone(accountId, code);
          setStatus('changed');
        } else {
          setStatus('failed');
        }
        return false;
      }
    };
    const next = chain.current.then(run);
    chain.current = next;
    return next;
  }

  function onChangeText(value: string) {
    setShown(title);
    setText(value);
    setProblem(null);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => void send('draft', { text: value }), DRAFT_DELAY_MS);
  }

  async function finish(state: 'answered' | 'not_sure') {
    if (timer.current) clearTimeout(timer.current);
    if (state === 'answered') {
      if (starters.some((x) => stem(x) === stem(text))) {
        setProblem(t('questions.unfinished'));
        return;
      }
      if (why && !text.trim()) {
        setProblem(t('questions.needText'));
        return;
      }
      const missing =
        question.kind === 'text' ? !text.trim() : choices.length < 1 || choices.length > question.max_choices;
      if (missing) {
        setProblem(
          question.kind === 'text'
            ? t('questions.needText')
            : question.kind === 'multi'
              ? t('questions.needChoices', { max: question.max_choices })
              : t('questions.needChoice'),
        );
        return;
      }
    }
    setProblem(null);
    // Keep a short reply as a draft. Never turn arbitrary free text into a follow-up.
    if (
      state === 'answered' &&
      question.kind === 'text' &&
      canAsk &&
      /^(yes|no|ok|okay|maybe|نعم|لا|ربما|حسنًا)[.!؟?]?$/iu.test(text.trim())
    ) {
      requestExample();
      void send('draft', { text });
      return;
    }
    setBusy(true);
    if (
      state === 'not_sure' &&
      question.kind === 'text' &&
      question.prompt &&
      !answer &&
      !text &&
      canAsk &&
      (await changePrompt('easy'))
    )
      return;
    const value =
      state === 'not_sure' ? {} : question.kind === 'text' ? { text } : why ? { text, choices } : { choices };
    const ok = await send(state, value);
    setBusy(false);
    if (ok) onDone();
  }

  const statusText =
    status === 'saved'
      ? t('questions.saved')
      : status === 'kept'
        ? t('questions.keptHere')
        : status === 'failed'
          ? t('questions.saveFailed')
          : status === 'changed'
            ? t('questions.changedElsewhere')
            : null;

  return (
    <Screen
      testID="questions-screen"
      footer={
        why ? (
          <Button
            label={last ? t('questions.done') : t('questions.next')}
            onPress={() => void finish('answered')}
            loading={busy}
            testID="question-next"
          />
        ) : (
          <ChoicePair
            quiet={{
              label: t('questions.notSure'),
              onPress: () => void finish('not_sure'),
              disabled: busy,
              testID: 'question-not-sure',
            }}
            main={{
              label: last ? t('questions.done') : t('questions.next'),
              onPress: () => void finish('answered'),
              loading: busy,
              testID: 'question-next',
            }}
          />
        )
      }>
      <ProgressLine
        total={total}
        current={position}
        accessibilityLabel={t('questions.progress', { current: position, total })}
        onBack={onBack}
        testID="questions-progress"
      />
      {welcome ? (
        <Text variant="label" tone="muted" testID="questions-welcome-back">
          {t('questions.welcomeBack')}
        </Text>
      ) : null}
      {intro ? (
        <View style={styles.intro} testID="questions-intro">
          <Text variant="title" accessibilityRole="header">
            {t('questions.title')}
          </Text>
          <Text variant="note" tone="muted">
            {t('questions.intro')}
          </Text>
          <Text variant="note" tone="muted">
            {t('questions.aiSeparate')}
          </Text>
        </View>
      ) : null}
      {previous ? (
        <View style={styles.previous} testID="questions-previous">
          <Text variant="note" tone="muted" numberOfLines={2}>
            {previous.question.prompt ?? t(`questions.items.${previous.question.code}.question`)}
          </Text>
          <HelloBubble text={answerText(previous.question, previous.answer, t)} tone="you" />
        </View>
      ) : null}
      <FadeIn>
        <View style={styles.body}>
          {question.source === 'ai' ? (
            <View testID="ai-question-badge" style={styles.badge}>
              <Sparkles size={18} color={color.textOnAi} />
              <Text variant="label">{t('questions.aiMark')}</Text>
            </View>
          ) : null}
          <Text variant="headline" accessibilityRole="header" testID="question-title">
            {title}
          </Text>
          {question.kind === 'text' ? (
            <>
              {question.prompt && !answer && !text && (question.swaps ?? 0) < 2 ? (
                <Button
                  label={t('questions.another')}
                  variant="ghost"
                  disabled={busy}
                  onPress={() => void changePrompt('swap')}
                  testID="question-swap"
                />
              ) : null}
              {showExample ? <Text accessibilityRole="alert">{t('questions.exampleRequest')}</Text> : null}
              <TextField
                label={t('questions.yourAnswer')}
                value={text}
                selection={picked === undefined ? undefined : { start: picked, end: picked }}
                onSelectionChange={() => setPicked(undefined)}
                onChangeText={onChangeText}
                maxLength={question.max_chars}
                multiline
                error={problem ?? undefined}
                testID="question-text"
              />
              <Text variant="note" tone="muted" testID="question-no-contact">
                {t('questions.noContact')}
              </Text>
              <Text variant="note" tone="muted">
                {t('questions.examplesLabel')}
              </Text>
              <View style={styles.examples}>
                {examples.map((example) => (
                  <Chip
                    key={example}
                    label={example}
                    selected={false}
                    onPress={() => {
                      if (text.trim()) return;
                      const start = question.source === 'ai' ? example.replace(/…$/u, ' ') : example;
                      onChangeText(start);
                      setPicked(start.length);
                    }}
                    testID="question-example"
                  />
                ))}
              </View>
            </>
          ) : (
            <>
              {why ? (
                <>
                  <Text>{t('questions.whyVisibility')}</Text>
                  <TextField
                    label={t('questions.whyWords')}
                    placeholder={t('questions.whyExample')}
                    value={text}
                    onChangeText={(value) => {
                      setText(value);
                      setProblem(null);
                    }}
                    maxLength={140}
                    multiline
                    testID="why-words"
                  />
                </>
              ) : null}
              {question.kind === 'multi' ? (
                <ChipGroup
                  multiple
                  label={t('questions.needChoices', { max: question.max_choices })}
                  value={choices}
                  onChange={(value) => {
                    setProblem(null);
                    setChoices(value.slice(0, question.max_choices));
                  }}
                  options={question.choices.map((choice) => ({
                    value: choice,
                    label: t(`questions.items.${code}.choices.${choice}`),
                  }))}
                  testID="question-choices"
                />
              ) : (
                <ChipGroup
                  label={t('questions.yourAnswer')}
                  value={choices[0] ?? null}
                  onChange={(value) => {
                    setProblem(null);
                    setChoices([value]);
                  }}
                  options={question.choices.map((choice) => ({
                    value: choice,
                    label: t(`questions.items.${code}.choices.${choice}`),
                  }))}
                  testID="question-choices"
                />
              )}
              {problem ? (
                <Text tone="danger" accessibilityRole="alert" testID="question-problem">
                  {problem}
                </Text>
              ) : null}
            </>
          )}
          {statusText ? (
            <Text
              variant="note"
              tone={status === 'failed' ? 'danger' : 'muted'}
              accessibilityLiveRegion="polite"
              testID="question-status">
              {statusText}
            </Text>
          ) : null}
        </View>
      </FadeIn>
    </Screen>
  );
}

/** An answer as words: the text, the chosen labels, or "Not sure yet". */
export function answerText(question: Question, answer: Answer, t: TFunction): string {
  if (answer.state === 'not_sure') return t('questions.notSureAnswer');
  if (question.kind === 'text') return answer.text ?? '';
  const names = answer.choices
    .map((choice) => t(`questions.items.${question.code}.choices.${choice}`))
    .join(', ');
  return answer.text ? [names, answer.text].join(' · ') : names;
}

/** The next question fades in; with "reduce motion" it is simply there. */
function FadeIn({ children }: { children: ReactNode }) {
  const reduced = useReduceMotionSetting();
  const [opacity] = useState(() => new Animated.Value(0));
  useEffect(() => {
    if (reduced === null) return; // a frame at most, until the OS answers
    if (reduced) {
      opacity.setValue(1);
      return;
    }
    const fade = Animated.timing(opacity, {
      toValue: 1,
      duration: motion.duration.base,
      useNativeDriver: true,
    });
    fade.start();
    return () => fade.stop();
  }, [reduced, opacity]);
  return <Animated.View style={{ opacity }}>{children}</Animated.View>;
}

const styles = StyleSheet.create({
  badge: {
    alignSelf: 'flex-start',
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.xs,
    backgroundColor: color.ai,
    borderRadius: radius.full,
    paddingHorizontal: space.md,
    paddingVertical: space.xs,
  },
  intro: { gap: space.xs },
  previous: { gap: space.xs, opacity: 0.72 },
  body: { gap: space.md },
  examples: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
});

function Activation() {
  const router = useRouter();
  const client = useQueryClient();
  const language = useAppLanguage();
  const { t } = useTranslation();
  const { mutate, isError } = useMutation({
    mutationFn: async () => {
      const href = await afterOnboardingHref();
      const account = await api.completeOnboarding();
      return { href, account };
    },
    onSuccess: ({ account, href }) => {
      client.removeQueries({ queryKey: ['onboarding'] });
      updateAccount(account);
      prepareOwnerPage(client, language);
      router.replace(href);
    },
  });
  const started = useRef(false);
  useEffect(() => {
    if (!started.current) {
      started.current = true;
      mutate();
    }
  }, [mutate]);
  return (
    <Screen testID="onboarding-activate">
      {isError ? (
        <ScreenState kind="error" title={t('questions.how.load')} onRetry={() => mutate()} />
      ) : (
        <ScreenState kind="loading" />
      )}
    </Screen>
  );
}
