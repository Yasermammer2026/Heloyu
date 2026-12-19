import { color, elevation, radius, space } from '@heloyu/design-tokens';
import { X } from './icons';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Modal, Pressable, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { IconButton } from './icon-button';
import { Text } from './text';
import { useReducedMotion } from './use-reduced-motion';

export type SheetProps = {
  visible: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  testID?: string;
};

/** Bottom sheet for short choices (e.g. who sees a line, block/report). Back and backdrop close it. */
export function Sheet({ visible, onClose, title, children, testID }: SheetProps) {
  const { t } = useTranslation();
  const insets = useSafeAreaInsets();
  const reducedMotion = useReducedMotion();
  return (
    <Modal
      transparent
      statusBarTranslucent
      navigationBarTranslucent
      visible={visible}
      animationType={reducedMotion ? 'none' : 'slide'}
      onRequestClose={onClose}
      testID={testID ? `${testID}-modal` : undefined}>
      <View style={styles.root}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t('ui.close')}
          onPress={onClose}
          style={styles.backdrop}
          testID={testID ? `${testID}-backdrop` : undefined}
        />
        <View
          accessibilityViewIsModal
          testID={testID}
          style={[styles.panel, { paddingBottom: insets.bottom + space.lg }]}>
          <View style={styles.handle} />
          <View style={styles.header}>
            <Text variant="headline" style={styles.title}>
              {title}
            </Text>
            <IconButton icon={X} accessibilityLabel={t('ui.close')} onPress={onClose} />
          </View>
          {children}
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, justifyContent: 'flex-end' },
  backdrop: { position: 'absolute', top: 0, bottom: 0, start: 0, end: 0, backgroundColor: color.overlay },
  panel: {
    backgroundColor: color.background,
    borderTopLeftRadius: radius.lg + space.xs,
    borderTopRightRadius: radius.lg + space.xs,
    paddingHorizontal: space.lg,
    paddingTop: space.sm,
    gap: space.md,
    shadowColor: elevation.overlay.shadowColor,
    shadowOpacity: elevation.overlay.shadowOpacity,
    shadowRadius: elevation.overlay.shadowRadius,
    shadowOffset: { width: 0, height: -elevation.overlay.shadowOffsetY },
    elevation: elevation.overlay.elevation,
  },
  handle: { alignSelf: 'center', width: 40, height: 4, borderRadius: 2, backgroundColor: color.border },
  header: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  title: { flex: 1 },
});
