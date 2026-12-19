import { useMutation } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '@/lib/api';
import { Button, TextField } from '@/ui';

import { errorMessage, fieldErrors } from '../errors';
import { deviceBinding } from '../secure';
import { startSession } from '../session';
import { asciiDigits, codeProblem, passwordProblem } from '../validation';
import { AuthFrame } from './auth-frame';
import { PasswordField } from './password-field';

/** The emailed code plus a new password; every other session is signed out by the API. */
export function ResetScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const { email = '' } = useLocalSearchParams<{ email?: string }>();
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<{ code?: string; new_password?: string }>({});

  const reset = useMutation({
    mutationFn: async (value: string) =>
      api.resetPassword({
        email,
        code: value,
        new_password: password,
        device_binding: await deviceBinding(),
      }),
    onSuccess: async (session) => {
      await startSession(session);
      router.replace('/');
    },
    onError: (error) => setErrors(fieldErrors(error, t)),
  });

  function submit() {
    const value = asciiDigits(code).trim();
    const codeIssue = codeProblem(value);
    const passwordIssue = passwordProblem(password);
    const problems = {
      ...(codeIssue ? { code: t(`auth.errors.${codeIssue}`) } : {}),
      ...(passwordIssue ? { new_password: t(`auth.errors.${passwordIssue}`) } : {}),
    };
    setErrors(problems);
    if (Object.keys(problems).length === 0) reset.mutate(value);
  }

  const hasFieldErrors = reset.isError && Object.keys(fieldErrors(reset.error, t)).length > 0;

  return (
    <AuthFrame
      title={t('auth.reset.title')}
      lead={t('auth.reset.lead', { email: `\u2068${email}\u2069` })}
      error={reset.isError && !hasFieldErrors ? errorMessage(reset.error, t) : null}
      testID="reset-screen"
      footer={
        <Button
          label={t('auth.reset.submit')}
          fullWidth
          size="lg"
          loading={reset.isPending}
          onPress={submit}
          testID="reset-submit"
        />
      }>
      <TextField
        label={t('auth.verify.code')}
        value={code}
        onChangeText={(text) => setCode(text.replace(/[^\d\u0660-\u0669\u06F0-\u06F9]/g, ''))}
        error={errors.code}
        keyboardType="number-pad"
        maxLength={6}
        showCount={false}
        autoComplete="one-time-code"
        textContentType="oneTimeCode"
        testID="reset-code"
      />
      <PasswordField
        label={t('auth.reset.newPassword')}
        helper={t('auth.signUp.passwordHelp')}
        value={password}
        onChangeText={setPassword}
        error={errors.new_password}
        autoComplete="new-password"
        textContentType="newPassword"
        testID="reset-password"
      />
    </AuthFrame>
  );
}
