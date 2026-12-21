import { color, elevation, size, space } from '@heloyu/design-tokens';
import { Pressable, StyleSheet, View } from 'react-native';

import { Text } from './text';

export type SegmentedOption<T extends string> = { value: T; label: string };

export type SegmentedProps<T extends string> = {
  options: readonly SegmentedOption<T>[];
  value: T;
  onChange: (value: T) => void;
  /** Visible label above the control (V3 overline, e.g. "COMFORTABLE WITH"). */
  label?: string;
  disabled?: boolean;
  testID?: string;
};

/** Single choice on a sand track (V3 p. 6 "Comfortable with"). */
export function Segmented<T extends string>({
  options,
  value,
  onChange,
  label,
  disabled = false,
  testID,
}: SegmentedProps<T>) {
  return (
    <View style={styles.group} testID={testID}>
      {label ? (
        <Text variant="overline" tone="muted">
          {label}
        </Text>
      ) : null}
      <View
        accessibilityRole="radiogroup"
        accessibilityLabel={label}
        style={styles.track}
        testID={testID ? `${testID}-track` : undefined}>
        {options.map((option) => {
          const selected = option.value === value;
          return (
            <Pressable
              key={option.value}
              accessibilityRole="radio"
              accessibilityLabel={option.label}
              accessibilityState={{ checked: selected, disabled }}
              disabled={disabled}
              onPress={() => onChange(option.value)}
              testID={testID ? `${testID}-${option.value}` : undefined}
              style={[styles.segment, selected && styles.selected, disabled && styles.disabled]}>
              {/* No line limit: at large text sizes labels wrap rather than truncate. */}
              <Text variant="label" weight={selected ? 700 : 500} align="center">
                {option.label}
              </Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  group: { gap: space.sm },
  track: {
    flexDirection: 'row',
    backgroundColor: color.surfaceMuted,
    borderRadius: 999,
    padding: space.xs,
    gap: space.xs,
  },
  segment: {
    flex: 1,
    minHeight: size.touchTarget,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: 999,
    paddingHorizontal: space.sm,
  },
  // The chosen segment lifts off the sand track (refinement 2026-12).
  selected: {
    backgroundColor: color.surface,
    shadowColor: elevation.raised.shadowColor,
    shadowOpacity: elevation.raised.shadowOpacity,
    shadowRadius: elevation.raised.shadowRadius,
    shadowOffset: { width: 0, height: elevation.raised.shadowOffsetY },
    elevation: elevation.raised.elevation,
  },
  disabled: { opacity: 0.4 },
});
