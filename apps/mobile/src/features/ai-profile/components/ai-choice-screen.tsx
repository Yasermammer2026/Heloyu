import { color, radius, space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Button, Screen, Text, IconButton } from '@/ui';
import { ChevronLeft, FileText, Lock, Sparkles, type IconComponent } from '@/ui/icons';

import { useSetAiConsent } from '../data';

type Line = { icon: IconComponent; title: string; body: string; testID: string };

export function AiDetails() {
  const { t } = useTranslation();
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
    </View>
  );
}

export function AiChoiceScreen({ onAccepted }: { onAccepted?: () => void }) {
  const { t } = useTranslation();
  const router = useRouter();
  const choose = useSetAiConsent();
  const back = () => (router.canGoBack() ? router.back() : router.replace('/how-we-match'));
  return (
    <Screen
      testID="ai-choice"
      header={
        <IconButton
          icon={ChevronLeft}
          mirrored
          accessibilityLabel={t('ui.back')}
          testID="ai-back"
          onPress={back}
        />
      }
      footer={
        <View testID="ai-actions" style={styles.buttons}>
          <Button
            label={t('aiProfile.choice.yes')}
            fullWidth
            size="lg"
            loading={choose.isPending}
            onPress={() => choose.mutate(true, { onSuccess: onAccepted ?? back })}
            testID="ai-yes"
          />
        </View>
      }>
      <AiDetails />
      {choose.isError ? (
        <Text variant="note" tone="danger" accessibilityLiveRegion="polite" testID="ai-choice-failed">
          {t('aiProfile.choice.failed')}
        </Text>
      ) : null}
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
