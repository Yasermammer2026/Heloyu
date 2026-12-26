import { color, elevation, motion, palette, radius, space } from '@heloyu/design-tokens';
import { X } from './icons';
import { useEffect, useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import {
  Animated,
  KeyboardAvoidingView,
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  useWindowDimensions,
  View,
} from 'react-native';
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

/** Bottom sheet for choices (e.g. who sees a line, block/report, a country). Back and backdrop close it.
 * It never grows past the status bar: long content scrolls under the fixed header, and the sheet rises
 * above the keyboard (Android apps are edge-to-edge, so the window doesn't resize for it). */
export function Sheet({ visible, onClose, title, children, testID }: SheetProps) {
  const { t } = useTranslation();
  const insets = useSafeAreaInsets();
  const reducedMotion = useReducedMotion();
  const { height } = useWindowDimensions();
  const maxHeight = height - insets.top - space.xl;
  // The backdrop fades (the Modal) while the panel springs up from below on its own.
  const [rise] = useState(() => new Animated.Value(1));
  useEffect(() => {
    if (!visible) {
      rise.setValue(1);
      return;
    }
    if (reducedMotion) {
      rise.setValue(0);
      return;
    }
    Animated.spring(rise, { toValue: 0, useNativeDriver: true, ...motion.spring.gentle }).start();
  }, [visible, reducedMotion, rise]);
  const translateY = rise.interpolate({ inputRange: [0, 1], outputRange: [0, height * 0.6] });
  return (
    <Modal
      transparent
      statusBarTranslucent
      navigationBarTranslucent
      visible={visible}
      animationType={reducedMotion ? 'none' : 'fade'}
      onRequestClose={onClose}
      testID={testID ? `${testID}-modal` : undefined}>
      <KeyboardAvoidingView behavior="padding" style={styles.root}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t('ui.close')}
          onPress={onClose}
          style={styles.backdrop}
          testID={testID ? `${testID}-backdrop` : undefined}
        />
        <Animated.View
          accessibilityViewIsModal
          testID={testID}
          style={[
            styles.panel,
            { maxHeight, paddingBottom: insets.bottom + space.lg, transform: [{ translateY }] },
          ]}>
          <View style={styles.handle} />
          <View style={styles.header}>
            <Text variant="headline" style={styles.title}>
              {title}
            </Text>
            <IconButton
              icon={X}
              accessibilityLabel={t('ui.close')}
              onPress={onClose}
              testID={testID ? `${testID}-close` : undefined}
            />
          </View>
          <ScrollView
            style={styles.body}
            contentContainerStyle={styles.bodyContent}
            keyboardShouldPersistTaps="handled"
            testID={testID ? `${testID}-body` : undefined}>
            {children}
          </ScrollView>
        </Animated.View>
      </KeyboardAvoidingView>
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
  handle: { alignSelf: 'center', width: 40, height: 4, borderRadius: 2, backgroundColor: palette.pebble },
  header: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  title: { flex: 1 },
  body: { flexShrink: 1 },
  bodyContent: { gap: space.md },
});
