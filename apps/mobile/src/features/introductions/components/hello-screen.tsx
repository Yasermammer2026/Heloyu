import { ApiError } from '@heloyu/api-client';
import { radius, space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { useMyProfile } from '@/features/profile';
import { Button, HelloBubble, IconButton, Screen, ScreenState, Skeleton, Text, TextField } from '@/ui';
import { ChevronLeft } from '@/ui/icons';

import { useHello, useSaveHello } from '../data';

export const HELLO_LIMIT = 140;
/** The counter appears only near the limit (brief 5.3.4). */
const COUNTER_FROM = 110;

function problemOf(error: unknown): 'contact' | 'tooLong' | 'hidden' | null {
  if (!(error instanceof ApiError)) return null;
  const reasons = error.fields?.text ?? [];
  if (reasons.includes('contact_details')) return 'contact';
  if (reasons.includes('too_long')) return 'tooLong';
  if (reasons.includes('hidden_characters')) return 'hidden';
  return null;
}

/** Your hello (brief 5.3.4): the live preview is the hero, exactly as someone else will see it. */
export function HelloScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const hello = useHello();
  const save = useSaveHello();
  const profile = useMyProfile();
  const [text, setText] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const back = () => (router.canGoBack() ? router.back() : router.replace('/home'));

  if (hello.isError) {
    return (
      <Screen scroll={false} testID="hello-screen">
        <ScreenState kind="error" onRetry={() => void hello.refetch()} />
      </Screen>
    );
  }
  // Until the person types, the field shows the saved hello.
  const value = text ?? hello.data?.text ?? '';
  const trimmed = value.trim();
  const problem = save.isError ? problemOf(save.error) : null;
  const left = HELLO_LIMIT - [...value].length;
  const name = profile.data?.display_name ?? '';

  function submit(next: string | null) {
    setSaved(false);
    save.mutate(next, {
      onSuccess: (result) => {
        setText(result.text ?? '');
        setSaved(true);
      },
    });
  }

  return (
    <Screen
      testID="hello-screen"
      footer={
        <View style={styles.footer}>
          <Button
            label={saved ? t('people.hello.saved') : t('people.hello.save')}
            variant="you"
            size="lg"
            fullWidth
            loading={save.isPending}
            disabled={left < 0 || hello.isPending}
            onPress={() => submit(trimmed ? trimmed : null)}
            testID="hello-save"
          />
          {hello.data?.text ? (
            <Button
              label={t('people.hello.remove')}
              variant="ghost"
              onPress={() => submit(null)}
              testID="hello-remove"
            />
          ) : null}
        </View>
      }>
      <View style={styles.top}>
        <IconButton
          icon={ChevronLeft}
          accessibilityLabel={t('ui.back')}
          onPress={back}
          mirrored
          testID="hello-back"
        />
      </View>
      <Text variant="display" accessibilityRole="header">
        {t('people.hello.title')}
      </Text>
      <Text tone="muted">{t('people.hello.lead')}</Text>
      <View style={styles.preview} accessibilityLabel={t('people.hello.preview')} testID="hello-preview">
        <Text variant="overline" tone="muted">
          {t('people.hello.preview')}
        </Text>
        {hello.isPending ? (
          <Skeleton height={72} radius={radius.lg} />
        ) : (
          <HelloBubble
            text={trimmed || t('people.hello.placeholder')}
            author={name}
            tone="you"
            size="large"
            testID="hello-bubble"
          />
        )}
      </View>
      <TextField
        label={t('people.hello.title')}
        value={value}
        onChangeText={(next) => {
          setSaved(false);
          setText(next);
        }}
        placeholder={t('people.hello.placeholder')}
        multiline
        maxLength={HELLO_LIMIT + 20}
        testID="hello-input"
      />
      {left <= HELLO_LIMIT - COUNTER_FROM ? (
        <Text
          variant="note"
          tone={left < 0 ? 'danger' : 'muted'}
          accessibilityLiveRegion="polite"
          testID="hello-counter">
          {left < 0 ? t('people.hello.tooLong') : t('people.hello.left', { count: left })}
        </Text>
      ) : null}
      {problem ? (
        <Text tone="danger" accessibilityRole="alert" testID="hello-problem">
          {t(`people.hello.${problem}`)}
        </Text>
      ) : save.isError ? (
        <Text tone="danger" accessibilityRole="alert" testID="hello-error">
          {t('people.failed')}
        </Text>
      ) : null}
      <Text variant="note" tone="muted">
        {t('people.hello.optional')}
      </Text>
    </Screen>
  );
}

const styles = StyleSheet.create({
  top: { flexDirection: 'row', marginStart: -space.sm },
  preview: { gap: space.sm, paddingVertical: space.md },
  footer: { gap: space.xs },
});
