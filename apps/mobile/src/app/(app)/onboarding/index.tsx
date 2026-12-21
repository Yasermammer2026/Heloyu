import { Redirect } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { stepHref, useOnboarding } from '@/features/onboarding';
import { Screen, ScreenState } from '@/ui';

/** Resumes onboarding at the first step the server says is unanswered. */
export default function OnboardingResume() {
  const { t } = useTranslation();
  const state = useOnboarding();
  if (state.data) return <Redirect href={stepHref(state.data.step)} />;
  return (
    <Screen scroll={false}>
      {state.isError ? (
        <ScreenState kind="error" title={t('onboarding.errors.load')} onRetry={() => void state.refetch()} />
      ) : (
        <ScreenState kind="loading" />
      )}
    </Screen>
  );
}
