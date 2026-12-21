import { color, radius, size, space, typography } from '@heloyu/design-tokens';
import { useId, useState } from 'react';
import { StyleSheet, TextInput, View, type TextInputProps } from 'react-native';

import { Text } from './text';
import { fontFamily } from './theme';

export type CodeFieldProps = Omit<
  TextInputProps,
  'style' | 'value' | 'onChangeText' | 'maxLength' | 'placeholderTextColor' | 'multiline'
> & {
  label: string;
  value: string;
  onChangeText: (text: string) => void;
  /** Number of digits. Default 6. */
  length?: number;
  error?: string;
};

/**
 * A one-time code shown as digit cells. One real text field sits over the cells, so typing, pasting,
 * SMS/e-mail autofill, screen readers and tests all work with a single input. Digits always read left
 * to right, in Arabic too (numbers are not mirrored).
 */
export function CodeField({
  label,
  value,
  onChangeText,
  length = 6,
  error,
  onFocus,
  onBlur,
  testID,
  ...rest
}: CodeFieldProps) {
  const [focused, setFocused] = useState(false);
  const messageId = useId();
  const digits = Array.from({ length }, (_, index) => value[index] ?? '');
  const active = Math.min(value.length, length - 1);
  return (
    <View style={styles.wrapper}>
      <Text variant="label">{label}</Text>
      <View style={styles.cells} testID={testID ? `${testID}-field` : undefined}>
        {digits.map((digit, index) => {
          const current = focused && index === active;
          return (
            <View
              key={index}
              testID={testID ? `${testID}-cell-${index}` : undefined}
              style={[
                styles.cell,
                digit ? styles.filled : null,
                current ? styles.current : null,
                error ? styles.invalid : null,
              ]}>
              <Text variant="headline" align="center" style={styles.digit}>
                {digit}
              </Text>
            </View>
          );
        })}
        <TextInput
          accessibilityLabel={label}
          accessibilityHint={error}
          aria-describedby={error ? messageId : undefined}
          value={value}
          onChangeText={onChangeText}
          maxLength={length}
          keyboardType="number-pad"
          caretHidden
          contextMenuHidden={false}
          selectionColor="transparent"
          underlineColorAndroid="transparent"
          testID={testID}
          onFocus={(event) => {
            setFocused(true);
            onFocus?.(event);
          }}
          onBlur={(event) => {
            setFocused(false);
            onBlur?.(event);
          }}
          style={[styles.input, { fontFamily: fontFamily(400, 'latin') }]}
          {...rest}
        />
      </View>
      {error ? (
        <Text
          nativeID={messageId}
          variant="note"
          tone="danger"
          accessibilityRole="alert"
          accessibilityLiveRegion="polite">
          {error}
        </Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: { gap: space.sm },
  // Codes are left to right in every language.
  cells: { flexDirection: 'row', direction: 'ltr', gap: space.sm },
  cell: {
    flex: 1,
    maxWidth: 56,
    minHeight: size.controlLarge,
    borderRadius: radius.md,
    borderWidth: 1.5,
    borderColor: color.controlBorder,
    backgroundColor: color.surface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  filled: { borderColor: color.text },
  current: { borderColor: color.focus, borderWidth: 2.5 },
  invalid: { borderColor: color.danger, borderWidth: 2 },
  digit: { fontVariant: ['tabular-nums'] },
  // The real input covers the cells: taps focus it; its own text is invisible (the cells show it).
  input: {
    position: 'absolute',
    top: 0,
    bottom: 0,
    start: 0,
    end: 0,
    color: 'transparent',
    fontSize: typography.scale.body.size,
    textAlign: 'center',
  },
});
