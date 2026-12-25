import { color, radius, space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Button, Screen, Text } from '@/ui';
import { FileText, Lock, Sparkles, type IconComponent } from '@/ui/icons';

import { useSetAiConsent } from '../data';

type Line = { icon: IconComponent; title: string; body: string; testID: string };

/** Required before a question. Deferring continues onboarding without introductions. */
export function AiChoiceScreen({
  mode,
  onAccepted,
}: {
  onAccepted?: () => void;
  mode: 'onboarding' | 'settings';
}) {
  const { t } = useTranslation();
  const router = useRouter();
  const choose = useSetAiConsent();

  const done = () => {
    if (onAccepted) onAccepted();
    else if (mode === 'onboarding') router.push('/onboarding/questions');
    else if (router.canGoBack()) router.back();
    else router.replace('/how-we-match');
  };
  const pick = (enabled: boolean) => {
    if (!enabled) {
      if (mode === 'onboarding') router.push('/onboarding/promise');
      else router.back();
      return;
    }
    choose.mutate(enabled, { onSuccess: done });
  };

  const lines: Line[] = [
    {
      icon: FileText,
      title: t('aiProfile.choice.sentTitle'),
      body: t('aiProfile.choice.sent'),
      testID: 'ai-sent',
    },
    {
      icon: Lock,
      title: t('aiProfile.choice.neverTitle'),
      body: t('aiProfile.choice.never'),
      testID: 'ai-never',
    },
    {
      icon: Sparkles,
      title: t('aiProfile.choice.whoTitle'),
      body: t('aiProfile.choice.who'),
      testID: 'ai-who',
    },
  ];

  return (
    <Screen
      testID="ai-choice"
      headerColor={color.aiSurface}
      footer={
        <View testID="ai-actions" style={styles.buttons}>
          <Button
            label={t('aiProfile.choice.yes')}
            variant="primary"
            size="lg"
            fullWidth
            disabled={choose.isPending}
            onPress={() => pick(true)}
            testID="ai-yes"
          />
          <Button
            label={t('aiProfile.choice.no')}
            variant="ghost"
            size="lg"
            fullWidth
            disabled={choose.isPending}
            onPress={() => pick(false)}
            testID="ai-no"
          />
        </View>
      }>
      <View style={styles.page}>
        <View style={styles.badge}>
          <Sparkles color={color.textOnAi} size={18} />
          <Text variant="label" style={styles.onAi}>
            {t('aiProfile.choice.about')}
          </Text>
        </View>
        <Text variant="display" accessibilityRole="header">
          {t('aiProfile.choice.title')}
        </Text>
        <Text variant="note" tone="muted">
          {t('aiProfile.choice.later')}
        </Text>
        {lines.map(({ icon: Icon, title, body, testID }) => (
          <View key={testID} style={styles.line} testID={testID}>
            <Icon color={color.textOnAi} size={22} />
            <View style={styles.words}>
              <Text variant="bodyStrong">{title}</Text>
              <Text>{body}</Text>
            </View>
          </View>
        ))}

        {choose.isError ? (
          <Text variant="note" tone="danger" accessibilityLiveRegion="polite" testID="ai-choice-failed">
            {t('aiProfile.choice.failed')}
          </Text>
        ) : null}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  page: {
    gap: space.lg,
    padding: space.lg,
    borderRadius: radius.lg,
    backgroundColor: color.aiSurface,
  },
  badge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.xs,
    alignSelf: 'flex-start',
    paddingHorizontal: space.md,
    paddingVertical: space.xs,
    borderRadius: radius.full,
    backgroundColor: color.ai,
  },
  onAi: { color: color.text },
  line: { flexDirection: 'row', alignItems: 'flex-start', gap: space.md },
  words: { flex: 1, gap: space.xxs },
  buttons: { flex: 1, gap: space.sm },
});
