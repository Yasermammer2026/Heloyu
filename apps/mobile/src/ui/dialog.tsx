import { color, elevation, radius, space } from '@heloyu/design-tokens';
import { Modal, StyleSheet, View } from 'react-native';

import { Button } from './button';
import { Text } from './text';
import { useReducedMotion } from './use-reduced-motion';

export type DialogProps = {
  visible: boolean;
  title: string;
  message?: string;
  confirmLabel: string;
  onConfirm: () => void;
  cancelLabel: string;
  onCancel: () => void;
  /** Destructive confirmations use the danger button. */
  destructive?: boolean;
  testID?: string;
};

/** Centred confirmation. Back cancels; the safe action comes first. */
export function Dialog({
  visible,
  title,
  message,
  confirmLabel,
  onConfirm,
  cancelLabel,
  onCancel,
  destructive = false,
  testID,
}: DialogProps) {
  const reducedMotion = useReducedMotion();
  return (
    <Modal
      transparent
      statusBarTranslucent
      visible={visible}
      animationType={reducedMotion ? 'none' : 'fade'}
      onRequestClose={onCancel}>
      <View style={styles.backdrop}>
        <View accessibilityViewIsModal style={styles.card} testID={testID}>
          <Text variant="headline">{title}</Text>
          {message ? <Text>{message}</Text> : null}
          <View style={styles.actions}>
            <Button
              label={cancelLabel}
              variant="secondary"
              onPress={onCancel}
              testID={testID ? `${testID}-cancel` : undefined}
            />
            <Button
              label={confirmLabel}
              variant={destructive ? 'danger' : 'primary'}
              onPress={onConfirm}
              testID={testID ? `${testID}-confirm` : undefined}
            />
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: color.overlay, justifyContent: 'center', padding: space.lg },
  card: {
    backgroundColor: color.background,
    borderRadius: radius.lg + space.xs,
    padding: space.lg,
    gap: space.md,
    elevation: elevation.overlay.elevation,
  },
  actions: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'flex-end', gap: space.sm },
});
