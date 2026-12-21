import { ApiError } from '@heloyu/api-client';
import { useMutation } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '@/lib/api';
import { Button, TextField } from '@/ui';
import { ConversationArt } from '@/ui/illustrations';

import { errorMessage } from '../errors';
import { startSession } from '../session';
import { emailProblem } from '../validation';
import { AuthFrame } from './auth-frame';
import { PasswordField } from './password-field';

/** "I have an account": email and password. Errors never say whether the email exists. */
export function SignInScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});

  const signIn = useMutation({
    mutationFn: () => api.signIn({ email: email.trim(), password }),
    onSuccess: async (session) => {
      await startSession(session);
      router.replace('/');
    },
  });

  function submit() {
    const emailIssue = emailProblem(email);
    const problems = {
      ...(emailIssue ? { email: t(`auth.errors.${emailIssue}`) } : {}),
      ...(password ? {} : { password: t('auth.errors.required') }),
    };
    setErrors(problems);
    if (Object.keys(problems).length === 0) signIn.mutate();
  }

  const unverified = signIn.error instanceof ApiError && signIn.error.code === 'email_not_verified';

  return (
    <AuthFrame
      title={t('auth.signIn.title')}
      art={<ConversationArt width={150} testID="sign-in-art" />}
      error={signIn.isError ? errorMessage(signIn.error, t) : null}
      testID="sign-in-screen"
      footer={
        <Button
          label={t('auth.signIn.submit')}
          fullWidth
          size="lg"
          loading={signIn.isPending}
          onPress={submit}
          testID="sign-in-submit"
        />
      }>
      <TextField
        label={t('auth.signUp.email')}
        value={email}
        onChangeText={setEmail}
        error={errors.email}
        keyboardType="email-address"
        autoCapitalize="none"
        autoCorrect={false}
        autoComplete="email"
        textContentType="username"
        testID="sign-in-email"
      />
      <PasswordField
        label={t('auth.signUp.password')}
        value={password}
        onChangeText={setPassword}
        error={errors.password}
        autoComplete="current-password"
        textContentType="password"
        testID="sign-in-password"
      />
      {unverified ? (
        <Button
          label={t('auth.verify.changeEmail')}
          variant="secondary"
          onPress={() => router.push('/sign-up')}
          testID="sign-in-sign-up"
        />
      ) : null}
      <Button
        label={t('auth.signIn.forgot')}
        variant="ghost"
        onPress={() => router.push({ pathname: '/forgot', params: { email: email.trim() } })}
        testID="sign-in-forgot"
      />
    </AuthFrame>
  );
}
