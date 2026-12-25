import { Redirect } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { stepHref, useOnboarding } from '@/features/onboarding';

import { useQuestions } from '@/features/questions';
import { Screen, ScreenState } from '@/ui';

export default function OnboardingResume() {
  const { t } = useTranslation();
  const state = useOnboarding();
  const pending = state.data?.step === 'questions';
  const questions = useQuestions(pending);
  if (state.data && (!pending || questions.data)) return <Redirect href={stepHref(state.data.step)} />;
  const failed = state.isError || (pending && questions.isError);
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
