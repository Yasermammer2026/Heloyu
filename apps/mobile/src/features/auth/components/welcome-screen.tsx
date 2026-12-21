import { color, radius, size, space } from '@heloyu/design-tokens';
import { getDirection, type Language } from '@heloyu/localization';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api } from '@/lib/api';
import { devToolsEnabled } from '@/lib/dev-tools';
import { setLanguage } from '@/providers/i18n';
import { Button, OfflineBanner, Text } from '@/ui';
import { Apple, GraduationCap, Lock, Mail, type IconProps } from '@/ui/icons';

import { errorMessage } from '../errors';
import { OAuthCancelled, signInWithProvider } from '../oauth';
import { startSession } from '../session';
import { useAppLanguage } from '../use-language';
import { GreetingHero } from './greeting-hero';

function GoogleMark({ color: tint }: IconProps) {
  // Text "G" rather than Google's logo artwork, which may only be used under its brand terms.
  return (
    <Text variant="bodyStrong" color={tint}>
      G
    </Text>
  );
}

/** V3 p. 3: the first screen. Sign-in options come from the API, so unconfigured ones never show. */
export type WelcomeScreenProps = {
  /** "Student? Use your uni email": remembered so Campus (V3 p. 8) is offered after onboarding. */
  onStudent?: () => void;
};

export function WelcomeScreen({ onStudent }: WelcomeScreenProps = {}) {
  const { t, i18n } = useTranslation();
  const router = useRouter();
  const language = useAppLanguage();
  const options = useQuery({ queryKey: ['auth-options'], queryFn: api.authOptions });
  const providers = options.data?.providers ?? [];
  const oauth = useMutation({
    mutationFn: (provider: string) => signInWithProvider(api, provider, language),
    onSuccess: startSession,
  });
  const nextLanguage: Language = i18n.language === 'ar' ? 'en' : 'ar';
  const oauthError =
    oauth.isError && !(oauth.error instanceof OAuthCancelled) ? errorMessage(oauth.error, t) : null;

  return (
    <View style={styles.root} testID="welcome-screen">
      <SafeAreaView edges={['top']} style={styles.top}>
        <View style={styles.brandRow}>
          <Text variant="headline" accessibilityRole="header">
            {t('appName')}
          </Text>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t('auth.welcome.language')}
            accessibilityLanguage={nextLanguage}
            onPress={() => void setLanguage(nextLanguage)}
            hitSlop={space.sm}
            style={styles.language}
            testID="language-toggle">
            <Text variant="label" style={{ writingDirection: getDirection(nextLanguage) }}>
              {t('switchLanguage')}
            </Text>
          </Pressable>
        </View>
        <GreetingHero />
      </SafeAreaView>
      <SafeAreaView edges={['bottom']} style={styles.panel}>
        <OfflineBanner />
        <Text variant="display" accessibilityRole="header" testID="welcome-headline">
          {t('auth.welcome.headline')}
        </Text>
        {oauthError ? (
          <Text tone="danger" accessibilityRole="alert" testID="auth-error">
            {oauthError}
          </Text>
        ) : null}
        {providers.includes('apple') ? (
          <Button
            label={t('auth.welcome.apple')}
            icon={Apple}
            fullWidth
            size="lg"
            loading={oauth.isPending && oauth.variables === 'apple'}
            onPress={() => oauth.mutate('apple')}
            testID="welcome-apple"
          />
        ) : null}
        <View style={styles.pair}>
          {providers.includes('google') ? (
            <View style={styles.half}>
              <Button
                label={t('auth.welcome.google')}
                icon={GoogleMark}
                variant="secondary"
                fullWidth
                size="lg"
                loading={oauth.isPending && oauth.variables === 'google'}
                onPress={() => oauth.mutate('google')}
                testID="welcome-google"
              />
            </View>
          ) : null}
          <View style={styles.half}>
            <Button
              label={t('auth.welcome.email')}
              icon={Mail}
              variant={providers.includes('google') ? 'secondary' : 'primary'}
              fullWidth
              size="lg"
              onPress={() => router.push('/sign-up')}
              testID="welcome-email"
            />
          </View>
        </View>
        <Button
          label={t('auth.welcome.student')}
          icon={GraduationCap}
          variant="sun"
          fullWidth
          size="lg"
          onPress={() => {
            onStudent?.();
            router.push({ pathname: '/sign-up', params: { student: '1' } });
          }}
          testID="welcome-student"
        />
        <View style={styles.footer}>
          <Button
            label={t('auth.welcome.haveAccount')}
            variant="ghost"
            onPress={() => router.push('/sign-in')}
            testID="welcome-sign-in"
          />
          <View style={styles.private}>
            <Lock color={color.textMuted} size={size.icon} />
            <Text variant="note" tone="muted">
              {t('auth.welcome.privateByDefault')}
            </Text>
          </View>
        </View>
        {devToolsEnabled() ? (
          <Button
            label={t('devShowcase.title')}
            variant="ghost"
            onPress={() => router.push('/foundation')}
            testID="open-dev-tools"
          />
        ) : null}
      </SafeAreaView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: color.you },
  top: { flex: 1 },
  brandRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: space.lg,
    paddingVertical: space.sm,
    backgroundColor: color.you,
  },
  language: {
    minHeight: size.touchTarget,
    minWidth: size.touchTarget,
    alignItems: 'center',
    justifyContent: 'center',
  },
  panel: {
    backgroundColor: color.background,
    borderTopStartRadius: radius.lg,
    borderTopEndRadius: radius.lg,
    paddingHorizontal: space.lg,
    paddingTop: space.lg,
    gap: space.sm + space.xs,
  },
  pair: { flexDirection: 'row', gap: space.sm + space.xs },
  half: { flex: 1 },
  footer: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    flexWrap: 'wrap',
    gap: space.sm,
  },
  private: { flexDirection: 'row', alignItems: 'center', gap: space.xs },
});
