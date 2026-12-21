import { color, size, space, tone as tones, type ToneName } from '@heloyu/design-tokens';
import type { IconComponent } from './icons';
import { Pressable, StyleSheet, View, type PressableProps } from 'react-native';

import { Text } from './text';
import { bubbleCorners, hitSlopFor } from './theme';

export type ChipProps = Omit<PressableProps, 'children' | 'style'> & {
  label: string;
  selected: boolean;
  /** Colour when selected (V3 p. 6: interests take a person-colour, scope uses ink). */
  tone?: ToneName;
  icon?: IconComponent;
  /** `checkbox` for multi-select groups, `radio` for single-select. */
  role?: 'checkbox' | 'radio';
  /** `bubble` is the larger speech-bubble chip used for scope (p. 6 "Look first"). */
  shape?: 'pill' | 'bubble';
};

export function Chip({
  label,
  selected,
  tone = 'you',
  icon: Icon,
  role = 'checkbox',
  shape = 'pill',
  disabled = false,
  ...rest
}: ChipProps) {
  const palette = selected ? tones[tone] : { background: color.surface, foreground: color.text };
  const height = shape === 'bubble' ? size.control : size.chip;
  return (
    <Pressable
      accessibilityRole={role}
      accessibilityLabel={label}
      accessibilityState={{ checked: selected, disabled }}
      disabled={disabled}
      hitSlop={hitSlopFor(height, height)}
      style={({ pressed }) => [
        styles.base,
        shape === 'bubble' ? [styles.bubble, bubbleCorners('bottomStart', 20)] : styles.pill,
        {
          minHeight: height,
          backgroundColor: palette.background,
          borderColor: selected ? palette.background : color.controlBorder,
        },
        pressed && styles.pressed,
        disabled && styles.disabled,
      ]}
      {...rest}>
      {Icon ? <Icon color={palette.foreground} size={size.icon} /> : null}
      <Text variant="label" color={palette.foreground}>
        {label}
      </Text>
    </Pressable>
  );
}

export type ChipOption<T extends string> = { value: T; label: string; tone?: ToneName; icon?: IconComponent };

type GroupBase<T extends string> = {
  options: readonly ChipOption<T>[];
  /** Visible group label (V3 overline, e.g. "LOVE TALKING ABOUT"). */
  label?: string;
  shape?: ChipProps['shape'];
  disabled?: boolean;
  testID?: string;
};

export type ChipGroupProps<T extends string> = GroupBase<T> &
  (
    | { multiple: true; value: readonly T[]; onChange: (value: T[]) => void }
    | { multiple?: false; value: T | null; onChange: (value: T) => void }
  );

/** Wrapping group of chips: multi-select (checkboxes) or single-select (radio group). */
export function ChipGroup<T extends string>(props: ChipGroupProps<T>) {
  const { options, label, shape, disabled, testID } = props;
  const isSelected = (value: T) => (props.multiple ? props.value.includes(value) : props.value === value);
  const toggle = (value: T) => {
    if (props.multiple) {
      props.onChange(
        props.value.includes(value) ? props.value.filter((v) => v !== value) : [...props.value, value],
      );
    } else {
      props.onChange(value);
    }
  };
  return (
    <View style={styles.group} testID={testID}>
      {label ? (
        <Text variant="overline" tone="muted">
          {label}
        </Text>
      ) : null}
      <View
        accessibilityRole={props.multiple ? undefined : 'radiogroup'}
        accessibilityLabel={label}
        style={styles.wrap}
        testID={testID ? `${testID}-options` : undefined}>
        {options.map((option) => (
          <Chip
            key={option.value}
            label={option.label}
            icon={option.icon}
            tone={option.tone}
            shape={shape}
            role={props.multiple ? 'checkbox' : 'radio'}
            selected={isSelected(option.value)}
            disabled={disabled}
            onPress={() => toggle(option.value)}
            testID={testID ? `${testID}-${option.value}` : undefined}
          />
        ))}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  base: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: space.sm,
    borderWidth: 1.5,
    paddingHorizontal: space.md,
  },
  pill: { borderRadius: 999 },
  bubble: { flexGrow: 1, paddingHorizontal: space.md },
  pressed: { opacity: 0.8 },
  disabled: { opacity: 0.4 },
  group: { gap: space.sm },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
});
