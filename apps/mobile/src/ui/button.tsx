import { color, size, space, tone as tones } from '@heloyu/design-tokens';
import { ChevronRight, type IconComponent } from './icons';
import { ActivityIndicator, Pressable, StyleSheet, View, type PressableProps } from 'react-native';

import { mirrorStyle } from './direction';
import { Text } from './text';

export type ButtonVariant = 'primary' | 'you' | 'sun' | 'secondary' | 'ghost' | 'danger';

const variants: Record<ButtonVariant, { background: string; foreground: string; border?: string }> = {
  primary: tones.ink,
  you: tones.you,
  sun: tones.sun,
  secondary: { background: color.surface, foreground: color.text, border: color.border },
  ghost: { background: 'transparent', foreground: color.text },
  danger: tones.danger,
};

export type ButtonProps = Omit<PressableProps, 'children' | 'style'> & {
  label: string;
  variant?: ButtonVariant;
  size?: 'md' | 'lg';
  icon?: IconComponent;
  /** V3 "next" buttons end with a chevron, mirrored in Arabic. */
  chevron?: boolean;
  loading?: boolean;
  fullWidth?: boolean;
};

/** V3 pill button. Ink for the main action, tangerine for "meet", ghost for the quiet alternative. */
export function Button({
  label,
  variant = 'primary',
  size: buttonSize = 'md',
  icon: Icon,
  chevron = false,
  loading = false,
  fullWidth = false,
  disabled = false,
  accessibilityState,
  ...rest
}: ButtonProps) {
  const palette = variants[variant];
  const inactive = disabled || loading;
  const ghost = variant === 'ghost';
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ ...accessibilityState, disabled: inactive, busy: loading }}
      disabled={inactive}
      style={({ pressed }) => [
        styles.base,
        {
          minHeight: buttonSize === 'lg' ? size.controlLarge : size.control,
          backgroundColor: palette.background,
          borderColor: palette.border ?? palette.background,
          paddingHorizontal: ghost ? space.sm : buttonSize === 'lg' ? space.lg + space.xs : space.lg,
        },
        fullWidth && styles.fullWidth,
        pressed && !inactive && styles.pressed,
        disabled && styles.disabled,
      ]}
      {...rest}>
      {loading ? (
        <ActivityIndicator color={palette.foreground} size="small" testID="button-spinner" />
      ) : Icon ? (
        <Icon color={palette.foreground} size={size.icon} />
      ) : null}
      <Text
        variant="bodyStrong"
        align="center"
        color={palette.foreground}
        style={ghost ? styles.underline : undefined}
        numberOfLines={2}>
        {label}
      </Text>
      {chevron && !loading ? (
        <View style={mirrorStyle()} testID="button-chevron">
          <ChevronRight color={palette.foreground} size={size.icon} strokeWidth={2.5} />
        </View>
      ) : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: space.sm,
    alignSelf: 'flex-start',
    borderRadius: 999,
    borderWidth: 1.5,
    paddingVertical: space.sm,
  },
  fullWidth: { alignSelf: 'stretch' },
  pressed: { opacity: 0.85, transform: [{ scale: 0.98 }] },
  disabled: { opacity: 0.4 },
  underline: { textDecorationLine: 'underline' },
});
