import { color, radius, size, space } from '@heloyu/design-tokens';
import { Pressable, StyleSheet, View } from 'react-native';

import { Sheet, Text } from '@/ui';
import type { IconComponent } from '@/ui/icons';

export type RadioOption<T extends string> = {
  value: T;
  label: string;
  description?: string;
  icon?: IconComponent;
  /** Shown but not choosable, with its description saying why. */
  disabled?: boolean;
};

export type RadioSheetProps<T extends string> = {
  visible: boolean;
  title: string;
  options: readonly RadioOption<T>[];
  value: T | null;
  onPick: (value: T) => void;
  onClose: () => void;
  testID?: string;
};

/** One choice in a sheet, announced as a radio group with the current choice checked (pre-authorised
 * refinement of the V3 p. 27 visibility sheet). Picking closes the sheet. */
export function RadioSheet<T extends string>({
  visible,
  title,
  options,
  value,
  onPick,
  onClose,
  testID,
}: RadioSheetProps<T>) {
  return (
    <Sheet visible={visible} onClose={onClose} title={title} testID={testID}>
      <View accessibilityRole="radiogroup" style={styles.group}>
        {options.map((option) => {
          const checked = option.value === value;
          const Icon = option.icon;
          return (
            <Pressable
              key={option.value}
              accessibilityRole="radio"
              accessibilityState={{ checked, disabled: !!option.disabled }}
              accessibilityLabel={
                option.description ? `${option.label}, ${option.description}` : option.label
              }
              disabled={option.disabled}
              onPress={() => onPick(option.value)}
              testID={testID ? `${testID}-${option.value}` : undefined}
              style={({ pressed }) => [
                styles.option,
                checked && styles.checked,
                option.disabled && styles.disabled,
                pressed && styles.pressed,
              ]}>
              {Icon ? <Icon size={22} color={color.text} /> : null}
              <View style={styles.text}>
                <Text variant="label">{option.label}</Text>
                {option.description ? (
                  <Text variant="note" tone="muted">
                    {option.description}
                  </Text>
                ) : null}
              </View>
              <View style={[styles.radio, checked && styles.radioOn]}>
                {checked ? <View style={styles.dot} /> : null}
              </View>
            </Pressable>
          );
        })}
      </View>
    </Sheet>
  );
}

const styles = StyleSheet.create({
  group: { gap: space.sm },
  option: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    minHeight: size.touchTarget,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    borderRadius: radius.md,
    borderWidth: 1.5,
    borderColor: color.controlBorder,
    backgroundColor: color.surface,
  },
  checked: { borderColor: color.text, borderWidth: 2 },
  disabled: { opacity: 0.55 },
  pressed: { opacity: 0.8 },
  text: { flex: 1, gap: space.xxs },
  radio: {
    width: 22,
    height: 22,
    borderRadius: 11,
    borderWidth: 2,
    borderColor: color.controlBorder,
    alignItems: 'center',
    justifyContent: 'center',
  },
  radioOn: { borderColor: color.text },
  dot: { width: 10, height: 10, borderRadius: 5, backgroundColor: color.text },
});
