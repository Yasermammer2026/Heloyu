import type { LegalKind, RegisterBody } from '@heloyu/api-client';
import { space } from '@heloyu/design-tokens';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { api } from '@/lib/api';
import { Button, Checkbox, Text, TextField } from '@/ui';

import { errorMessage, fieldErrors } from '../errors';
import { usePendingRegistration } from '../pending';
import { deviceBinding } from '../secure';
import { useAppLanguage } from '../use-language';
import { birthdayProblem, emailProblem, isoDate, passwordProblem, type DateParts } from '../validation';
import { AuthFrame } from './auth-frame';
import { BirthdayField } from './birthday-field';
import { LegalSheet } from './legal-sheet';
import { PasswordField } from './password-field';

type Errors = Partial<Record<'email' | 'password' | 'date_of_birth' | 'accept_terms', string>>;

/** Email sign-up: the API checks age and terms before any account exists, then emails a code. */
export function SignUpScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const language = useAppLanguage();
  const { student } = useLocalSearchParams<{ student?: string }>();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [birthday, setBirthday] = useState<DateParts>({ day: '', month: '', year: '' });
  const [agreed, setAgreed] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const [reading, setReading] = useState<LegalKind | null>(null);

  const versions = useQuery({
    queryKey: ['legal-versions', language],
    queryFn: async () => {
      const [terms, privacy] = await Promise.all([
        api.legal('terms', language),
        api.legal('privacy', language),
      ]);
      return { terms: terms.version, privacy: privacy.version };
    },
  });

  const register = useMutation({
    mutationFn: async (body: RegisterBody) => {
      await api.register(body);
      return body;
    },
    onSuccess: (body) => {
      usePendingRegistration.setState({ body });
      router.push({ pathname: '/verify', params: { email: body.email } });
    },
    onError: (error) => setErrors(fieldErrors(error, t)),
  });

  function submit() {
    const problems: Errors = {};
    const emailIssue = emailProblem(email);
    const passwordIssue = passwordProblem(password);
    const birthdayIssue = birthdayProblem(birthday);
    if (emailIssue) problems.email = t(`auth.errors.${emailIssue}`);
    if (passwordIssue) problems.password = t(`auth.errors.${passwordIssue}`);
    if (birthdayIssue) problems.date_of_birth = t(`auth.errors.${birthdayIssue}`);
    if (!agreed) problems.accept_terms = t('auth.errors.terms_required');
    setErrors(problems);
    if (Object.keys(problems).length > 0 || !versions.data) return;
    void deviceBinding().then((binding) =>
      register.mutate({
        email: email.trim(),
        password,
        date_of_birth: isoDate(birthday) ?? '',
        terms_version: versions.data.terms,
        privacy_version: versions.data.privacy,
        accept_terms: true,
        language,
        device_binding: binding,
      }),
    );
  }

  const formError = register.isError
    ? Object.keys(fieldErrors(register.error, t)).length > 0
      ? null
      : errorMessage(register.error, t)
    : versions.isError
      ? errorMessage(versions.error, t)
      : null;

  return (
    <AuthFrame
      title={t('auth.signUp.title')}
      lead={student ? t('auth.signUp.studentNote') : undefined}
      error={formError}
      testID="sign-up-screen"
      footer={
        <Button
          label={t('auth.signUp.submit')}
          fullWidth
          size="lg"
          loading={register.isPending}
          disabled={!versions.data}
          onPress={submit}
          testID="sign-up-submit"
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
        textContentType="emailAddress"
        testID="sign-up-email"
      />
      <PasswordField
        label={t('auth.signUp.password')}
        helper={t('auth.signUp.passwordHelp')}
        value={password}
        onChangeText={setPassword}
        error={errors.password}
        autoComplete="new-password"
        textContentType="newPassword"
        testID="sign-up-password"
      />
      <BirthdayField value={birthday} onChange={setBirthday} error={errors.date_of_birth} />
      <Checkbox
        checked={agreed}
        onChange={setAgreed}
        label={t('auth.signUp.agree')}
        error={errors.accept_terms}
        testID="sign-up-agree"
      />
      <View style={styles.links}>
        <Button
          label={t('auth.signUp.readTerms')}
          variant="ghost"
          onPress={() => setReading('terms')}
          testID="read-terms"
        />
        <Button
          label={t('auth.signUp.readPrivacy')}
          variant="ghost"
          onPress={() => setReading('privacy')}
          testID="read-privacy"
        />
      </View>
      {versions.isPending ? (
        <Text variant="note" tone="muted">
          {t('ui.loading')}
        </Text>
      ) : null}
      <LegalSheet kind={reading} onClose={() => setReading(null)} />
    </AuthFrame>
  );
}

const styles = StyleSheet.create({ links: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm } });
