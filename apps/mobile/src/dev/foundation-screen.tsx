import { space } from '@heloyu/design-tokens';
import { getDirection, type Language } from '@heloyu/localization';
import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { I18nManager, StyleSheet, View } from 'react-native';

import { api } from '@/lib/api';
import { devToolsEnabled } from '@/lib/dev-tools';
import { setLanguage } from '@/providers/i18n';
import { Button, Screen, Text } from '@/ui';

/** Development only: proves the toolchain end to end (API reachability, language direction). */
export default function FoundationScreen() {
  const { t, i18n } = useTranslation();
  const router = useRouter();
  const health = useQuery({ queryKey: ['health'], queryFn: api.getHealth });

  const status = health.isPending ? 'checking' : health.isSuccess ? 'ok' : 'unreachable';
  const nextLanguage: Language = i18n.language === 'ar' ? 'en' : 'ar';

  return (
    <Screen>
      <View style={styles.row}>
        <Text variant="display" tone="you" style={styles.title}>
          {t('appName')}
        </Text>
        <Button
          label={t('switchLanguage')}
          variant="primary"
          onPress={() => void setLanguage(nextLanguage)}
          testID="language-toggle"
        />
      </View>
      <Text variant="headline">{t('tagline')}</Text>
      <Text tone={status === 'ok' ? 'partner' : 'muted'} weight={500} testID="api-status">
        {t(`apiStatus.${status}`)}
      </Text>
      <Text variant="note" tone="muted" testID="layout-direction">
        {t('layoutDirection', {
          direction: `${I18nManager.isRTL ? 'RTL' : 'LTR'} · ${getDirection(i18n.language)}`,
        })}
      </Text>
      {devToolsEnabled() ? (
        <Button
          label={t('devShowcase.title')}
          variant="secondary"
          onPress={() => router.push('/showcase')}
          testID="open-showcase"
        />
      ) : null}
      {devToolsEnabled() ? (
        <Button
          label="Phase 4 states"
          variant="secondary"
          onPress={() => router.push('/people-states')}
          testID="open-people-states"
        />
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: space.md },
  title: { flexShrink: 1 },
});
