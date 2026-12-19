import type { LegalKind } from '@heloyu/api-client';
import { space } from '@heloyu/design-tokens';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { api } from '@/lib/api';
import { Button, Checkbox } from '@/ui';

import { errorMessage, fieldErrors } from '../errors';
import { endSession, updateAccount } from '../session';
import { useAppLanguage } from '../use-language';
import { birthdayProblem, isoDate, type DateParts } from '../validation';
import { AuthFrame } from './auth-frame';
import { BirthdayField } from './birthday-field';
import { LegalSheet } from './legal-sheet';

/** After Google or Apple sign-in: the same age and terms check email sign-up makes up front. */
export function EligibilityScreen() {
  const { t } = useTranslation();
  const language = useAppLanguage();
  const [birthday, setBirthday] = useState<DateParts>({ day: '', month: '', year: '' });
  const [agreed, setAgreed] = useState(false);
  const [errors, setErrors] = useState<{ date_of_birth?: string; accept_terms?: string }>({});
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
  const confirm = useMutation({
    mutationFn: (body: { date_of_birth: string; terms_version: string; privacy_version: string }) =>
      api.confirmEligibility(body),
    onSuccess: updateAccount,
    onError: (error) => setErrors(fieldErrors(error, t)),
  });

  function submit() {
    const issue = birthdayProblem(birthday);
    const problems = {
      ...(issue ? { date_of_birth: t(`auth.errors.${issue}`) } : {}),
      ...(agreed ? {} : { accept_terms: t('auth.errors.terms_required') }),
    };
    setErrors(problems);
    if (Object.keys(problems).length > 0 || !versions.data) return;
    confirm.mutate({
      date_of_birth: isoDate(birthday) ?? '',
      terms_version: versions.data.terms,
      privacy_version: versions.data.privacy,
    });
  }

  const hasFieldErrors = confirm.isError && Object.keys(fieldErrors(confirm.error, t)).length > 0;

  return (
    <AuthFrame
      title={t('auth.eligibility.title')}
      lead={t('auth.eligibility.lead')}
      back={false}
      error={confirm.isError && !hasFieldErrors ? errorMessage(confirm.error, t) : null}
      testID="eligibility-screen"
      footer={
        <View style={styles.footer}>
          <Button
            label={t('auth.eligibility.submit')}
            fullWidth
            size="lg"
            loading={confirm.isPending}
            disabled={!versions.data}
            onPress={submit}
            testID="eligibility-submit"
          />
          <Button
            label={t('auth.home.signOut')}
            variant="ghost"
            onPress={() => void endSession(api.signOut)}
            testID="eligibility-sign-out"
          />
        </View>
      }>
      <BirthdayField value={birthday} onChange={setBirthday} error={errors.date_of_birth} />
      <Checkbox
        checked={agreed}
        onChange={setAgreed}
        label={t('auth.signUp.agree')}
        error={errors.accept_terms}
        testID="eligibility-agree"
      />
      <View style={styles.links}>
        <Button label={t('auth.signUp.readTerms')} variant="ghost" onPress={() => setReading('terms')} />
        <Button label={t('auth.signUp.readPrivacy')} variant="ghost" onPress={() => setReading('privacy')} />
      </View>
      <LegalSheet kind={reading} onClose={() => setReading(null)} />
    </AuthFrame>
  );
}

const styles = StyleSheet.create({
  footer: { gap: space.xs },
  links: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
});
