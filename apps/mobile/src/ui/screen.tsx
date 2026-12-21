import { color, space } from '@heloyu/design-tokens';
import type { ReactNode, Ref } from 'react';
import { KeyboardAvoidingView, ScrollView, StyleSheet, View, type ScrollViewInstance } from 'react-native';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';

import { OfflineBanner, useIsOffline } from './offline-banner';

export type ScreenProps = {
  children: ReactNode;
  /** Scroll the content (default). Turn off for full-height layouts such as states. */
  scroll?: boolean;
  /** Pinned bottom bar, e.g. a note and the "Next" button (V3 pp. 5–7). */
  footer?: ReactNode;
  /** Full-bleed band above the content that also fills the status-bar area (e.g. V3 p. 8's sun header). */
  header?: ReactNode;
  /** Colour behind the header and the status bar. */
  headerColor?: string;
  /** The header scrolls away with the content (long pages such as V3 p. 27); the status bar keeps its colour. */
  scrollHeader?: boolean;
  /** Show the offline banner at the top when the device is offline. Default on. */
  offlineBanner?: boolean;
  /** The scrolling body, for screens that bring a section back into view (e.g. after a sheet closes). */
  scrollRef?: Ref<ScrollViewInstance>;
  testID?: string;
};

/** Paper background, safe areas, keyboard avoidance and scrolling for every screen. */
export function Screen({
  children,
  scroll = true,
  footer,
  header,
  headerColor,
  scrollHeader = false,
  offlineBanner = true,
  scrollRef,
  testID,
}: ScreenProps) {
  const insets = useSafeAreaInsets();
  // The banner's slot exists only while offline: an empty padded slot showed as a stripe under coloured
  // headers (UI audit 2026-12).
  const offline = useIsOffline();
  const band = header ? (
    <View
      style={[
        styles.header,
        { paddingTop: scrollHeader ? space.md : insets.top, backgroundColor: headerColor },
      ]}>
      {header}
    </View>
  ) : null;
  const inScroll = scroll && scrollHeader && band !== null;
  const body = scroll ? (
    <ScrollView
      ref={scrollRef}
      testID={testID ? `${testID}-scroll` : undefined}
      contentContainerStyle={inScroll ? styles.grow : styles.content}
      keyboardShouldPersistTaps="handled"
      keyboardDismissMode="interactive">
      {inScroll ? (
        <>
          {band}
          <View style={styles.content}>{children}</View>
        </>
      ) : (
        children
      )}
    </ScrollView>
  ) : (
    <View style={[styles.content, styles.fill]}>{children}</View>
  );
  return (
    <SafeAreaView
      style={styles.screen}
      edges={header ? ['bottom', 'left', 'right'] : undefined}
      testID={testID}>
      {inScroll ? (
        <View style={{ height: insets.top, backgroundColor: headerColor }} testID="screen-status-bar" />
      ) : (
        band
      )}
      {/* Android apps are edge-to-edge, so the window no longer resizes for the keyboard: pad on both
          platforms (Expo keyboard-handling guide), or pinned footers stay under the keyboard. */}
      <KeyboardAvoidingView behavior="padding" style={styles.fill}>
        {offlineBanner && offline ? (
          <View style={styles.banner} testID="screen-offline-slot">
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
  grow: { flexGrow: 1 },
  content: { padding: space.lg, gap: space.md, flexGrow: 1 },
  banner: { paddingHorizontal: space.lg, paddingTop: space.sm },
  header: { paddingHorizontal: space.lg, paddingBottom: space.xl },
  footer: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: space.md,
    paddingHorizontal: space.lg,
    paddingVertical: space.md,
  },
});
