import { color, size, space } from '@heloyu/design-tokens';
import { useNetInfo } from '@react-native-community/netinfo';
import { WifiOff } from './icons';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Text } from './text';

/** True only when the device reports no connection or no internet; unknown (null) is not offline. */
export function useIsOffline(): boolean {
  const { isConnected, isInternetReachable } = useNetInfo();
  return isConnected === false || isInternetReachable === false;
}

export type OfflineBannerProps = {
  /** Override the detected state (previews and tests). */
  offline?: boolean;
  testID?: string;
};

/** V3 p. 2: an ink pill, "Offline · messages wait". Announced when it appears. */
export function OfflineBanner({ offline, testID = 'offline-banner' }: OfflineBannerProps) {
  const detected = useIsOffline();
  const { t } = useTranslation();
  if (!(offline ?? detected)) return null;
  return (
    <View
      accessible
      accessibilityRole="alert"
      accessibilityLiveRegion="polite"
      style={styles.banner}
      testID={testID}>
      <WifiOff color={color.textInverse} size={size.icon} />
      <Text variant="label" tone="inverse" style={styles.label}>
        {t('ui.offlineBanner')}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  banner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm + space.xxs,
    backgroundColor: color.text,
    borderRadius: 999,
    minHeight: size.touchTarget,
    paddingHorizontal: space.md + space.xs,
  },
  label: { flexShrink: 1 },
});
