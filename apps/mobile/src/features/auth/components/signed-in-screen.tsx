import { space } from '@heloyu/design-tokens';
import { useMutation } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { api } from '@/lib/api';
import { devToolsEnabled } from '@/lib/dev-tools';
import { Button, Screen, Text } from '@/ui';
import { LogOut } from '@/ui/icons';

import { endSession, useSession } from '../session';

/** Placeholder after sign-in until onboarding (3.4) takes over this route. */
export function SignedInScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const account = useSession((state) => state.account);
  const signOut = useMutation({ mutationFn: (everywhere: boolean) => endSession(api.signOut, everywhere) });
  return (
    <Screen testID="signed-in-screen">
      <Text variant="display" accessibilityRole="header">
        {t('auth.home.title')}
      </Text>
      <Text tone="muted">{t('auth.home.lead')}</Text>
      {account?.email ? (
        <Text variant="note" tone="muted" testID="signed-in-email">
          {`\u2068${account.email}\u2069`}
        </Text>
      ) : null}
      <View style={styles.actions}>
        <Button
          label={t('auth.home.profile')}
          variant="primary"
          onPress={() => router.push('/profile')}
          testID="open-profile"
        />
        {devToolsEnabled() ? (
          <Button
            label={t('safety.demo.title')}
            variant="ghost"
            onPress={() => router.push('/safety-demo')}
            testID="open-safety-demo"
          />
        ) : null}
        <Button
          label={t('auth.home.signOut')}
          icon={LogOut}
          variant="secondary"
          loading={signOut.isPending && signOut.variables === false}
          onPress={() => signOut.mutate(false)}
          testID="sign-out"
        />
        <Button
          label={t('auth.home.signOutEverywhere')}
          variant="ghost"
          loading={signOut.isPending && signOut.variables === true}
          onPress={() => signOut.mutate(true)}
          testID="sign-out-everywhere"
        />
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({ actions: { gap: space.sm, marginTop: space.lg } });
