import { color, space } from '@heloyu/design-tokens';
import { getDirection, type Language } from '@heloyu/localization';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { I18nManager, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api } from '@/lib/api';
import { setLanguage } from '@/providers/i18n';

/** Phase 2 foundation screen: proves the toolchain end to end. Not a product screen. */
export default function FoundationScreen() {
  const { t, i18n } = useTranslation();
  const health = useQuery({ queryKey: ['health'], queryFn: api.getHealth });

  const status = health.isPending ? 'checking' : health.isSuccess ? 'ok' : 'unreachable';
  const nextLanguage: Language = i18n.language === 'ar' ? 'en' : 'ar';

  return (
    <SafeAreaView style={styles.screen}>
      <View style={styles.row}>
        <Text style={styles.title}>{t('appName')}</Text>
        <Pressable
          accessibilityRole="button"
          onPress={() => void setLanguage(nextLanguage)}
          style={styles.toggle}
          testID="language-toggle">
          <Text style={styles.toggleText}>{t('switchLanguage')}</Text>
        </Pressable>
      </View>
      <Text style={styles.body}>{t('tagline')}</Text>
      <Text style={[styles.body, status === 'ok' ? styles.ok : styles.muted]} testID="api-status">
        {t(`apiStatus.${status}`)}
      </Text>
      <Text style={styles.muted} testID="layout-direction">
        {t('layoutDirection', {
          direction: `${I18nManager.isRTL ? 'RTL' : 'LTR'} · ${getDirection(i18n.language)}`,
        })}
      </Text>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: color.background, padding: space.lg, gap: space.md },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  title: { fontSize: 32, fontWeight: '700', color: color.you },
  toggle: {
    backgroundColor: color.partner,
    borderRadius: 999,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
  },
  toggleText: { color: color.background, fontWeight: '700' },
  body: { fontSize: 18, fontWeight: '400', color: color.text, textAlign: 'left' },
  ok: { color: color.partner },
  muted: { color: color.text, opacity: 0.6, textAlign: 'left' },
});
