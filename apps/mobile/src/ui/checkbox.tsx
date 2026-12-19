import { color, size, space } from '@heloyu/design-tokens';
import { Check } from './icons';
import { Pressable, StyleSheet, View, type PressableProps } from 'react-native';

import { Text } from './text';
import { bubbleCorners } from './theme';

export type CheckboxProps = Omit<PressableProps, 'children' | 'style' | 'onPress'> & {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
  /** Validation message, e.g. when a required confirmation is missing. */
  error?: string;
};

/** Bubble-shaped checkbox with its label; the whole row is the touch target (V3 p. 7). */
export function Checkbox({ checked, onChange, label, error, disabled = false, ...rest }: CheckboxProps) {
  return (
    <View style={styles.wrapper}>
      <Pressable
        accessibilityRole="checkbox"
        accessibilityLabel={label}
        accessibilityHint={error}
        accessibilityState={{ checked, disabled }}
        disabled={disabled}
        onPress={() => onChange(!checked)}
        style={[styles.row, disabled && styles.disabled]}
        {...rest}>
        <View
          style={[
            styles.box,
            bubbleCorners('bottomStart', 10),
            checked ? styles.checked : styles.unchecked,
            error && !checked ? styles.invalid : null,
          ]}>
          {checked ? <Check color={color.textInverse} size={16} strokeWidth={3} /> : null}
        </View>
        <Text variant="bodyStrong" style={styles.label}>
          {label}
        </Text>
      </Pressable>
      {error ? (
        <Text variant="note" tone="danger" accessibilityRole="alert" accessibilityLiveRegion="polite">
          {error}
        </Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: { gap: space.xs },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: size.touchTarget },
  box: { width: size.checkbox, height: size.checkbox, alignItems: 'center', justifyContent: 'center' },
  checked: { backgroundColor: color.text },
  unchecked: { backgroundColor: color.surface, borderWidth: 2, borderColor: color.text },
  invalid: { borderColor: color.danger },
  label: { flexShrink: 1 },
  disabled: { opacity: 0.4 },
});
