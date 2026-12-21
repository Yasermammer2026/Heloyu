import type { Onboarding, OnboardingStep } from '@heloyu/api-client';
import { space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Screen, ScreenState, StepHeader, Text, type ScreenProps } from '@/ui';

import { STEPS, stepNumber } from '../data';

export type OnboardingFrameProps = {
  step: OnboardingStep;
  title?: string;
  children: ReactNode;
  footer?: ReactNode;
  /** A sentence about the whole step, e.g. a save error, announced to screen readers. */
  error?: string | null;
  scrollRef?: ScreenProps['scrollRef'];
  testID?: string;
};

/** Back control and progress dots, the step title, then the step (V3 pp. 4–7). */
export function OnboardingFrame({
  step,
  title,
  children,
  footer,
  error,
  scrollRef,
  testID,
}: OnboardingFrameProps) {
  const router = useRouter();
  const first = stepNumber(step) === 1;
  return (
    <Screen footer={footer} scrollRef={scrollRef} testID={testID}>
      <View style={styles.header}>
        <StepHeader
          total={STEPS.length}
          current={stepNumber(step)}
          onBack={first ? undefined : () => router.back()}
          testID="onboarding-progress"
        />
      </View>
      {title ? (
        <Text variant="display" accessibilityRole="header">
          {title}
        </Text>
      ) : null}
      {error ? (
        <Text
          tone="danger"
          weight={500}
          accessibilityRole="alert"
          accessibilityLiveRegion="assertive"
          testID="onboarding-error">
          {error}
        </Text>
      ) : null}
      {children}
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { marginHorizontal: -space.sm },
});

export type StepLoaderProps = {
  step: OnboardingStep;
  state: { data?: Onboarding | undefined; isError: boolean; refetch: () => unknown };
  children: (data: Onboarding) => ReactNode;
};

/** Waits for the saved answers, so each step's form starts from them (or offers a retry). */
export function StepLoader({ step, state, children }: StepLoaderProps) {
  const { t } = useTranslation();
  if (state.data) return children(state.data);
  return (
    <OnboardingFrame step={step}>
      {state.isError ? (
        <ScreenState kind="error" title={t('onboarding.errors.load')} onRetry={() => void state.refetch()} />
      ) : (
        <ScreenState kind="loading" />
      )}
    </OnboardingFrame>
  );
}
