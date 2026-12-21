import { color, radius, size, space, typography } from '@heloyu/design-tokens';
import type { IconComponent } from './icons';
import { useId, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, TextInput, View, type TextInputProps } from 'react-native';

import { alignForDirection, isRTL } from './direction';
import { detectDirection, hasArabic } from './script';
import { Text } from './text';
import { fontFamily } from './theme';

export type TextFieldProps = Omit<TextInputProps, 'style' | 'placeholderTextColor'> & {
  label: string;
  helper?: string;
  /** Validation message; shown in place of the helper and announced. */
  error?: string;
  /** Adds "Optional" after the label (V3 marks optional questions, p. 5). */
  optional?: boolean;
  icon?: IconComponent;
  /** Show "n/max" under the field when maxLength is set (default). Off for fixed-length codes and dates. */
  showCount?: boolean;
  /** Keep the label for screen readers only, e.g. V3's search box whose placeholder says what it is. */
  hideLabel?: boolean;
};

/**
 * Labelled input. Text direction and font follow what the person types, so an Arabic name typed in
 * the English UI (or the reverse) is shaped and aligned correctly.
 */
export function TextField({
  label,
  helper,
  error,
  optional = false,
  icon: Icon,
  showCount = true,
  hideLabel = false,
  value,
  placeholder,
  multiline,
  maxLength,
  onFocus,
  onBlur,
  editable = true,
  testID,
  ...rest
}: TextFieldProps) {
  const { t } = useTranslation();
  const [focused, setFocused] = useState(false);
  const messageId = useId();
  const sample = value || placeholder || '';
  const direction = detectDirection(sample, isRTL() ? 'rtl' : 'ltr');
  const message = error ?? helper;
  const fullLabel = optional ? `${label}, ${t('ui.optional')}` : label;

  return (
    <View style={styles.wrapper}>
      {hideLabel ? null : (
        <Text variant="label">
          {label}
          {optional ? <Text variant="note" tone="muted">{`  ${t('ui.optional')}`}</Text> : null}
        </Text>
      )}
      <View
        testID={testID ? `${testID}-field` : undefined}
        style={[
          styles.field,
          multiline ? styles.multiline : styles.singleLine,
          focused && styles.focused,
          error ? styles.invalid : null,
          !editable && styles.disabled,
        ]}>
        {Icon ? <Icon color={color.textMuted} size={size.icon} /> : null}
        <TextInput
          accessibilityLabel={fullLabel}
          accessibilityHint={message}
          accessibilityState={{ disabled: !editable }}
          aria-describedby={message ? messageId : undefined}
          editable={editable}
          maxLength={maxLength}
          multiline={multiline}
          placeholder={placeholder}
          placeholderTextColor={color.textMuted}
          testID={testID}
          value={value}
          onBlur={(event) => {
            setFocused(false);
            onBlur?.(event);
          }}
          onFocus={(event) => {
            setFocused(true);
            onFocus?.(event);
          }}
          style={[
            styles.input,
            {
              fontFamily: fontFamily(400, hasArabic(sample) ? 'arabic' : 'latin'),
              textAlign: alignForDirection(direction),
              writingDirection: direction,
            },
          ]}
          {...rest}
        />
      </View>
      <View style={styles.footer}>
        {message ? (
          <Text
            nativeID={messageId}
            variant="note"
            tone={error ? 'danger' : 'muted'}
            accessibilityRole={error ? 'alert' : undefined}
            accessibilityLiveRegion={error ? 'polite' : 'none'}
            style={styles.message}>
            {message}
          </Text>
        ) : (
          <View style={styles.message} />
        )}
        {maxLength != null && showCount ? (
          <Text
            variant="note"
            tone="muted"
            accessibilityLabel={t('ui.characterCount', { count: value?.length ?? 0, max: maxLength })}>
            {`${value?.length ?? 0}/${maxLength}`}
          </Text>
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: { gap: space.xs + space.xxs },
  field: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    backgroundColor: color.surface,
    borderColor: color.controlBorder,
    borderWidth: 1.5,
    paddingHorizontal: space.md,
  },
  singleLine: { minHeight: size.control, borderRadius: radius.lg },
  multiline: { minHeight: size.control * 2, borderRadius: radius.md, alignItems: 'flex-start' },
  focused: { borderColor: color.focus, borderWidth: 2 },
  invalid: { borderColor: color.danger, borderWidth: 2 },
  disabled: { opacity: 0.5 },
  input: {
    flex: 1,
    color: color.text,
    fontSize: typography.scale.body.size,
    paddingVertical: space.sm + space.xxs,
  },
  footer: { flexDirection: 'row', gap: space.sm },
  message: { flex: 1 },
});
