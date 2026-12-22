import { Redirect } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { stepHref, useOnboarding } from '@/features/onboarding';
import { questionsDone, useQuestions } from '@/features/questions';
import { Screen, ScreenState } from '@/ui';

/**
 * Resumes onboarding at the first step the server says is unanswered. Before the promise, a new client
 * also makes sure the questions about you are answered (the server's steps don't include them, so
 * older app versions keep working).
 */
export default function OnboardingResume() {
  const { t } = useTranslation();
  const state = useOnboarding();
  const atPromise = state.data?.step === 'promise';
  const questions = useQuestions(atPromise);
  if (state.data && !atPromise) return <Redirect href={stepHref(state.data.step)} />;
  if (atPromise && questions.data) {
    return <Redirect href={questionsDone(questions.data) ? stepHref('promise') : '/onboarding/questions'} />;
  }
  const failed = state.isError || (atPromise && questions.isError);
  return (
    <Screen scroll={false}>
      {failed ? (
        <ScreenState
          kind="error"
          title={t('onboarding.errors.load')}
          onRetry={() => void (state.isError ? state.refetch() : questions.refetch())}
        />
      ) : (
        <ScreenState kind="loading" />
      )}
    </Screen>
  );
}
