import { color, radius, space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, useWindowDimensions, View } from 'react-native';

import { BidiText, IconButton, Screen, Text, useKeyboardVisible } from '@/ui';
import { ChevronLeft } from '@/ui/icons';

export type AuthFrameProps = {
  title: string;
  lead?: string;
  /** An address the lead refers to (e.g. where a code went), on its own line so it never breaks a sentence. */
  address?: string;
  /** An illustration above the title; it steps aside on short screens and while the keyboard is open. */
  art?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  /** Show the back button (default). */
  back?: boolean;
  /** A sentence about the whole form, e.g. a server error, announced to screen readers. */
  error?: string | null;
  testID?: string;
};

/** Below this height (dp) a pinned footer plus the keyboard would leave room for barely one field. */
const SHORT_WINDOW = 720;

/** The frame shared by the sign-up, code, sign-in and password screens. */
export function AuthFrame({
  title,
  lead,
  address,
  art,
  children,
  footer,
  back = true,
  error,
  testID,
}: AuthFrameProps) {
  const { t } = useTranslation();
  const router = useRouter();
  const keyboard = useKeyboardVisible();
  const { height } = useWindowDimensions();
  // On short screens with the keyboard open, the main action moves into the form (after the fields)
  // instead of staying pinned above the keyboard, so the field being typed in stays visible.
  const inlineFooter = keyboard && height < SHORT_WINDOW;
  return (
    <Screen footer={inlineFooter ? undefined : footer} testID={testID}>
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
      {/* Decoration only: short screens need the room for the form and its errors. */}
      {art && !keyboard && height >= SHORT_WINDOW ? <View style={styles.art}>{art}</View> : null}
      <Text variant="title" accessibilityRole="header">
        {title}
      </Text>
      {lead ? <Text tone="muted">{lead}</Text> : null}
      {address ? (
        <View style={styles.address} testID={testID ? `${testID}-address` : undefined}>
          <BidiText variant="bodyStrong" text={address} />
        </View>
      ) : null}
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
      {inlineFooter && footer ? (
        <View style={styles.inlineFooter} testID="auth-inline-footer">
          {footer}
        </View>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', marginStart: -space.sm },
  body: { gap: space.md },
  art: { alignItems: 'flex-start', marginBottom: space.xs },
  address: {
    alignSelf: 'flex-start',
    maxWidth: '100%',
    backgroundColor: color.surfaceMuted,
    borderRadius: radius.md,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
  },
  inlineFooter: { paddingTop: space.sm },
});
