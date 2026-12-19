import { space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { IconButton, Screen, Text } from '@/ui';
import { ChevronLeft } from '@/ui/icons';

export type AuthFrameProps = {
  title: string;
  lead?: string;
  children: ReactNode;
  footer?: ReactNode;
  /** Show the back button (default). */
  back?: boolean;
  /** A sentence about the whole form, e.g. a server error, announced to screen readers. */
  error?: string | null;
  testID?: string;
};

/** The frame shared by the sign-up, code, sign-in and password screens. */
export function AuthFrame({ title, lead, children, footer, back = true, error, testID }: AuthFrameProps) {
  const { t } = useTranslation();
  const router = useRouter();
  return (
    <Screen footer={footer} testID={testID}>
      {back ? (
        <View style={styles.header}>
          <IconButton
            icon={ChevronLeft}
            mirrored
            accessibilityLabel={t('ui.back')}
            onPress={() => router.back()}
            testID="auth-back"
          />
        </View>
      ) : null}
      <Text variant="title" accessibilityRole="header">
        {title}
      </Text>
      {lead ? <Text tone="muted">{lead}</Text> : null}
      {error ? (
        <Text
          tone="danger"
          weight={500}
          accessibilityRole="alert"
          accessibilityLiveRegion="assertive"
          testID="auth-error">
          {error}
        </Text>
      ) : null}
      <View style={styles.body}>{children}</View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', marginStart: -space.sm },
  body: { gap: space.md },
});
