import { color, space } from '@heloyu/design-tokens';
import type { ReactNode } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { OfflineBanner } from './offline-banner';

export type ScreenProps = {
  children: ReactNode;
  /** Scroll the content (default). Turn off for full-height layouts such as states. */
  scroll?: boolean;
  /** Pinned bottom bar, e.g. a note and the "Next" button (V3 pp. 5–7). */
  footer?: ReactNode;
  /** Show the offline banner at the top when the device is offline. Default on. */
  offlineBanner?: boolean;
  testID?: string;
};

/** Paper background, safe areas, keyboard avoidance and scrolling for every screen. */
export function Screen({ children, scroll = true, footer, offlineBanner = true, testID }: ScreenProps) {
  const body = scroll ? (
    <ScrollView
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
      keyboardDismissMode="interactive">
      {children}
    </ScrollView>
  ) : (
    <View style={[styles.content, styles.fill]}>{children}</View>
  );
  return (
    <SafeAreaView style={styles.screen} testID={testID}>
      <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={styles.fill}>
        {offlineBanner ? (
          <View style={styles.banner}>
            <OfflineBanner />
          </View>
        ) : null}
        {body}
        {footer ? <View style={styles.footer}>{footer}</View> : null}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: color.background },
  fill: { flex: 1 },
  content: { padding: space.lg, gap: space.md, flexGrow: 1 },
  banner: { paddingHorizontal: space.lg, paddingTop: space.sm },
  footer: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: space.md,
    paddingHorizontal: space.lg,
    paddingVertical: space.md,
  },
});
