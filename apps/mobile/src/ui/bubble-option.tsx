import { color, size, space, tone as tones, type ToneName } from '@heloyu/design-tokens';
import type { IconComponent } from './icons';
import { Pressable, StyleSheet, View, type PressableProps } from 'react-native';

import { Text } from './text';
import { bubbleCorners } from './theme';

export type BubbleOptionProps = Omit<PressableProps, 'children' | 'style'> & {
  label: string;
  icon: IconComponent;
  selected: boolean;
  tone?: ToneName;
};

/** Icon in a 64 dp speech bubble with its label below (V3 p. 6: Text · Voice · Video · Partner · Circle). */
export function BubbleOption({
  label,
  icon: Icon,
  selected,
  tone = 'ink',
  disabled = false,
  ...rest
}: BubbleOptionProps) {
  const palette = selected ? tones[tone] : { background: color.surface, foreground: color.text };
  return (
    <Pressable
      accessibilityRole="checkbox"
      accessibilityLabel={label}
      accessibilityState={{ checked: selected, disabled }}
      disabled={disabled}
      style={({ pressed }) => [styles.root, pressed && styles.pressed, disabled && styles.disabled]}
      {...rest}>
      <View
        style={[
          styles.bubble,
          bubbleCorners('bottomStart', 26),
          {
            backgroundColor: palette.background,
            borderColor: selected ? palette.background : color.controlBorder,
          },
        ]}>
        <Icon color={palette.foreground} size={size.iconLarge} />
      </View>
      <Text variant="note" weight={700} align="center">
        {label}
      </Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  root: { alignItems: 'center', gap: space.xs, minWidth: size.bubbleOption },
  bubble: {
    width: size.bubbleOption,
    height: size.bubbleOption,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1.5,
  },
  pressed: { opacity: 0.8 },
  disabled: { opacity: 0.4 },
});
