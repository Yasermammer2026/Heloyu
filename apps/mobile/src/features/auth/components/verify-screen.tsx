import { useMutation } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '@/lib/api';
import { Button, Text, TextField } from '@/ui';

import { errorMessage } from '../errors';
import { usePendingRegistration } from '../pending';
import { deviceBinding } from '../secure';
import { startSession } from '../session';
import { asciiDigits, codeProblem } from '../validation';
import { AuthFrame } from './auth-frame';

export const RESEND_COOLDOWN_SECONDS = 30;

/** The 6-digit code from the email. Only this device can use it (device binding). */
export function VerifyScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const { email = '' } = useLocalSearchParams<{ email?: string }>();
  const pending = usePendingRegistration((state) => state.body);
  const [code, setCode] = useState('');
  const [problem, setProblem] = useState<string | undefined>();
  const [cooldown, setCooldown] = useState(RESEND_COOLDOWN_SECONDS);
  const [resent, setResent] = useState(false);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setTimeout(() => setCooldown((seconds) => seconds - 1), 1000);
    return () => clearTimeout(timer);
  }, [cooldown]);

  const verify = useMutation({
    mutationFn: async (value: string) =>
      api.verify({ email, code: value, device_binding: await deviceBinding() }),
    onSuccess: async (session) => {
      usePendingRegistration.setState({ body: null });
      await startSession(session);
      router.replace('/');
    },
  });
  const resend = useMutation({
    mutationFn: async () => {
      if (pending) await api.register(pending);
    },
    onSuccess: () => {
      setResent(true);
      setCooldown(RESEND_COOLDOWN_SECONDS);
    },
  });

  function submit() {
    const value = asciiDigits(code).trim();
    const issue = codeProblem(value);
    setProblem(issue ? t(`auth.errors.${issue}`) : undefined);
    if (!issue) verify.mutate(value);
  }

  const error = verify.isError
    ? errorMessage(verify.error, t)
    : resend.isError
      ? errorMessage(resend.error, t)
      : null;

  return (
    <AuthFrame
      title={t('auth.verify.title')}
      lead={t('auth.verify.sentTo', { email: `\u2068${email}\u2069` })}
      error={error}
      testID="verify-screen"
      footer={
        <Button
          label={t('auth.verify.submit')}
          fullWidth
          size="lg"
          loading={verify.isPending}
          onPress={submit}
          testID="verify-submit"
        />
      }>
      <TextField
        label={t('auth.verify.code')}
        value={code}
        onChangeText={(text) => setCode(text.replace(/[^\d\u0660-\u0669\u06F0-\u06F9]/g, ''))}
        error={problem}
        keyboardType="number-pad"
        maxLength={6}
        showCount={false}
        autoComplete="one-time-code"
        textContentType="oneTimeCode"
        autoFocus
        testID="verify-code"
      />
      {pending ? (
        <Button
          label={cooldown > 0 ? t('auth.verify.resendIn', { seconds: cooldown }) : t('auth.verify.resend')}
          variant="ghost"
          disabled={cooldown > 0}
          loading={resend.isPending}
          onPress={() => resend.mutate()}
          testID="verify-resend"
        />
      ) : null}
      {resent ? (
        <Text tone="partner" accessibilityLiveRegion="polite" testID="verify-resent">
          {t('auth.verify.resent')}
        </Text>
      ) : null}
      <Button
        label={t('auth.verify.changeEmail')}
        variant="ghost"
        onPress={() => router.replace('/sign-up')}
        testID="verify-change-email"
      />
    </AuthFrame>
  );
}
