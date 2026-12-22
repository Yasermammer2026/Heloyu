import { color, elevation, radius, size, space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { campusActive, useCampus } from '@/features/campus';
import { useOnboarding } from '@/features/onboarding';
import { useMyProfile, useSettings } from '@/features/profile';
import { useQuestions } from '@/features/questions';
import { devToolsEnabled } from '@/lib/dev-tools';
import {
  alignForDirection,
  BidiText,
  Button,
  IconButton,
  isRTL,
  Screen,
  ScreenState,
  Skeleton,
  Text,
  mirrorStyle,
} from '@/ui';
import {
  ChevronRight,
  GraduationCap,
  MessageCircleQuestion,
  Pause,
  Settings,
  UserRound,
  type IconComponent,
} from '@/ui/icons';
import { WaitingArt } from '@/ui/illustrations';

/**
 * The signed-in home: a calm summary built only from what the person already told us. It promises
 * nothing that isn't built (introductions arrive in a later phase) and every action leads to an
 * existing screen.
 */
export function HomeScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const profile = useMyProfile();
  const onboarding = useOnboarding();
  const campus = useCampus();
  const settings = useSettings();
  const questions = useQuestions();

  if (profile.isError) {
    return (
      <Screen scroll={false} testID="home-screen">
        <ScreenState kind="error" onRetry={() => void profile.refetch()} />
      </Screen>
    );
  }

  const name = profile.data?.display_name ?? null;
  const target = onboarding.data?.languages.targets.find((entry) => entry.active) ?? null;
  const membership = campus.data && campusActive(campus.data) ? campus.data.membership : null;
  const lines =
    profile.data?.lines.filter((line) => line.field !== 'age' && line.field !== 'university') ?? [];
  const filled = lines.filter((line) => line.value).length;
  const paused = settings.data?.matching_paused ?? false;

  return (
    <Screen testID="home-screen">
      <View style={styles.top}>
        <Text variant="headline" accessibilityRole="header">
          {t('appName')}
        </Text>
        <IconButton
          icon={Settings}
          accessibilityLabel={t('home.settings')}
          onPress={() => router.push('/profile')}
          testID="home-settings"
        />
      </View>

      <View style={styles.greeting}>
        {profile.isPending ? (
          <Skeleton width="70%" height={40} testID="home-greeting-loading" />
        ) : (
          <Text variant="display" accessibilityRole="header" testID="home-greeting">
            {name ? t('home.greeting', { name: `\u2068${name}\u2069` }) : t('home.greetingNoName')}
          </Text>
        )}
        <Text tone="muted">{t('home.lead')}</Text>
      </View>

      {target ? (
        <View style={[styles.card, styles.youCard]} testID="home-language">
          <Text variant="overline" tone="muted">
            {t('home.learning')}
          </Text>
          <View style={styles.languageRow}>
            <BidiText
              variant="title"
              text={target.language.native_name}
              style={{ textAlign: alignForDirection(isRTL() ? 'rtl' : 'ltr') }}
            />
            {target.language.native_name !== target.language.name ? (
              <Text tone="muted">{target.language.name}</Text>
            ) : null}
          </View>
          <Text variant="label">{t(`onboarding.languages.level.${target.level}`)}</Text>
        </View>
      ) : onboarding.isPending ? (
        <Skeleton height={112} radius={radius.lg} testID="home-language-loading" />
      ) : null}

      {questions.data && !questions.data.ready_for_matching ? (
        <HubRow
          icon={MessageCircleQuestion}
          title={t('questions.home.title')}
          detail={t('questions.home.body')}
          tint={color.youSurface}
          onPress={() => router.push('/questions')}
          testID="home-questions"
        />
      ) : null}

      <View style={[styles.card, styles.raisedCard]} testID="home-introductions">
        <WaitingArt width={160} />
        <Text variant="headline" align="center">
          {t('home.introductions.title')}
        </Text>
        <Text tone="muted" align="center">
          {t('home.introductions.body')}
        </Text>
        {paused ? (
          <View style={styles.paused} testID="home-paused">
            <Pause color={color.textMuted} size={size.icon} />
            <Text variant="note" tone="muted" style={styles.flex}>
              {t('home.introductions.paused')}
            </Text>
          </View>
        ) : null}
      </View>

      {membership ? (
        <HubRow
          icon={GraduationCap}
          title={t('home.campus.member', { university: membership.university.short_name })}
          detail={t('home.campus.memberDetail')}
          tint={color.highlightSurface}
          onPress={() => router.push('/profile')}
          testID="home-campus"
        />
      ) : null}

      <HubRow
        icon={UserRound}
        title={t('home.profile.title')}
        detail={profile.data ? t('home.profile.lines', { filled, total: lines.length }) : undefined}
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
    </Screen>
  );
}

function HubRow({
  icon: Icon,
  title,
  detail,
  tint = color.surfaceMuted,
  onPress,
  testID,
}: {
  icon: IconComponent;
  title: string;
  detail?: string;
  tint?: string;
  onPress: () => void;
  testID: string;
}): ReactNode {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={detail ? `${title}, ${detail}` : title}
      onPress={onPress}
      testID={testID}
      style={({ pressed }) => [styles.card, styles.row, pressed && styles.pressed]}>
      <View style={[styles.mark, { backgroundColor: tint }]}>
        <Icon color={color.text} size={size.iconLarge} />
      </View>
      <View style={styles.flex}>
        <Text variant="bodyStrong">{title}</Text>
        {detail ? (
          <Text variant="note" tone="muted">
            {detail}
          </Text>
        ) : null}
      </View>
      <View style={mirrorStyle()}>
        <ChevronRight color={color.textMuted} size={size.icon} />
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginEnd: -space.sm },
  greeting: { gap: space.xs, marginBottom: space.xs },
  card: {
    borderRadius: radius.lg,
    padding: space.lg,
    gap: space.sm,
    backgroundColor: color.surface,
    borderWidth: 1,
    borderColor: color.border,
  },
  youCard: { backgroundColor: color.youSurface, borderColor: color.youSurface },
  raisedCard: {
    alignItems: 'center',
    shadowColor: elevation.card.shadowColor,
    shadowOpacity: elevation.card.shadowOpacity,
    shadowRadius: elevation.card.shadowRadius,
    shadowOffset: { width: 0, height: elevation.card.shadowOffsetY },
    elevation: elevation.card.elevation,
  },
  languageRow: { gap: space.xxs },
  paused: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    alignSelf: 'stretch',
    backgroundColor: color.surfaceMuted,
    borderRadius: radius.md,
    padding: space.sm + space.xs,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    paddingVertical: space.md,
    minHeight: 72,
  },
  mark: {
    width: size.touchTarget,
    height: size.touchTarget,
    borderRadius: radius.md,
    alignItems: 'center',
    justifyContent: 'center',
  },
  pressed: { opacity: 0.85 },
  flex: { flex: 1 },
});
