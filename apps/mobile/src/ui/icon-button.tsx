import { color, size, tone as tones, type ToneName } from '@heloyu/design-tokens';
import type { IconComponent } from './icons';
import { Pressable, StyleSheet, View, type PressableProps } from 'react-native';

import { mirrorStyle } from './direction';
import { bubbleCorners } from './theme';

export type IconButtonProps = Omit<PressableProps, 'children' | 'style'> & {
  icon: IconComponent;
  /** Required: icon-only controls must be named for screen readers. */
  accessibilityLabel: string;
  /** `plain` has no background; tones draw a V3 icon bubble (p. 1 "icons speak first"). */
  tone?: ToneName | 'plain';
  /** Flip direction-bearing icons (back, chevrons) in Arabic. */
  mirrored?: boolean;
};

/** A 48 × 48 dp icon control. */
export function IconButton({
  icon: Icon,
  tone = 'plain',
  mirrored = false,
  disabled = false,
  accessibilityState,
  ...rest
}: IconButtonProps) {
  const palette = tone === 'plain' ? { background: 'transparent', foreground: color.text } : tones[tone];
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ ...accessibilityState, disabled }}
      disabled={disabled}
      style={({ pressed }) => [
        styles.base,
        tone !== 'plain' && bubbleCorners('bottomStart', 18),
        { backgroundColor: palette.background },
        pressed && styles.pressed,
        disabled && styles.disabled,
      ]}
      {...rest}>
      <View style={mirrored ? mirrorStyle() : undefined} testID="icon-button-icon">
        <Icon color={palette.foreground} size={size.iconLarge} />
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    width: size.touchTarget,
    height: size.touchTarget,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: size.touchTarget / 2,
  },
  pressed: { opacity: 0.7 },
  disabled: { opacity: 0.4 },
});
