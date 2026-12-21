import { useMutation } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '@/lib/api';
import { Button, TextField } from '@/ui';
import { MailArt } from '@/ui/illustrations';

import { errorMessage } from '../errors';
import { deviceBinding } from '../secure';
import { useAppLanguage } from '../use-language';
import { emailProblem } from '../validation';
import { AuthFrame } from './auth-frame';

/** Asks for a reset code. The answer is the same whether or not the email has an account. */
export function ForgotScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const language = useAppLanguage();
  const params = useLocalSearchParams<{ email?: string }>();
  const [email, setEmail] = useState(params.email ?? '');
  const [problem, setProblem] = useState<string | undefined>();

  const forgot = useMutation({
    mutationFn: async (address: string) =>
      api.forgotPassword({ email: address, device_binding: await deviceBinding(), language }),
    onSuccess: (_, address) => router.push({ pathname: '/reset', params: { email: address } }),
  });

  function submit() {
    const issue = emailProblem(email);
    setProblem(issue ? t(`auth.errors.${issue}`) : undefined);
    if (!issue) forgot.mutate(email.trim());
  }

  return (
    <AuthFrame
      title={t('auth.forgot.title')}
      lead={t('auth.forgot.lead')}
      art={<MailArt width={132} />}
      error={forgot.isError ? errorMessage(forgot.error, t) : null}
      testID="forgot-screen"
      footer={
        <Button
          label={t('auth.forgot.submit')}
          fullWidth
          size="lg"
          loading={forgot.isPending}
          onPress={submit}
          testID="forgot-submit"
        />
      }>
      <TextField
        label={t('auth.signUp.email')}
        value={email}
        onChangeText={setEmail}
        error={problem}
        keyboardType="email-address"
        autoCapitalize="none"
        autoCorrect={false}
        autoComplete="email"
        testID="forgot-email"
      />
    </AuthFrame>
  );
}
