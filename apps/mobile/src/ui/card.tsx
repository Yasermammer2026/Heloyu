import { color, radius, size, space, tone as tones, type ToneName } from '@heloyu/design-tokens';
import type { IconComponent } from './icons';
import { Children, Fragment, type ReactNode } from 'react';
import { Pressable, StyleSheet, useWindowDimensions, View, type ViewProps } from 'react-native';

import { Text } from './text';
import { bubbleCorners, LARGE_TEXT_SCALE, type BubbleTail } from './theme';

export type CardProps = ViewProps & {
  tone?: ToneName;
  /** Speech-bubble tail (V3 promise cards and settings tiles); `none` for plain rounded cards. */
  tail?: BubbleTail;
  /** Outline for light cards on paper. Default: on for `surface`. */
  bordered?: boolean;
};

export function Card({ tone = 'surface', tail = 'none', bordered, style, children, ...rest }: CardProps) {
  const outline = bordered ?? tone === 'surface';
  return (
    <View
      style={[
        styles.card,
        bubbleCorners(tail, radius.lg),
        { backgroundColor: tones[tone].background },
        outline && styles.bordered,
        style,
      ]}
      {...rest}>
      {children}
    </View>
  );
}

/** White rounded group of rows separated by hairlines (V3 p. 27 settings list). */
export function ListGroup({ children, style, ...rest }: ViewProps) {
  const rows = Children.toArray(children);
  return (
    <View style={[styles.group, style]} {...rest}>
      {rows.map((row, index) => (
        <Fragment key={index}>
          {index > 0 ? <View style={styles.divider} /> : null}
          {row}
        </Fragment>
      ))}
    </View>
  );
}

export type ListRowProps = {
  title: string;
  value?: string;
  icon?: IconComponent;
  onPress?: () => void;
  /** Control at the end of the row, e.g. a Toggle. */
  trailing?: ReactNode;
  tone?: 'default' | 'danger';
  testID?: string;
};

export function ListRow({
  title,
  value,
  icon: Icon,
  onPress,
  trailing,
  tone = 'default',
  testID,
}: ListRowProps) {
  const foreground = tone === 'danger' ? color.danger : color.text;
  // Large text: the value goes under the title so neither is squeezed, broken mid-word or truncated.
  const stacked = useWindowDimensions().fontScale >= LARGE_TEXT_SCALE;
  const titleText = (
    <Text variant="bodyStrong" color={foreground} style={stacked ? undefined : styles.title}>
      {title}
    </Text>
  );
  const content = (
    <>
      {Icon ? <Icon color={foreground} size={size.icon} /> : null}
      {stacked ? (
        <View style={styles.title} testID={testID ? `${testID}-stack` : undefined}>
          {titleText}
          {value ? (
            <Text variant="note" tone="muted">
              {value}
            </Text>
          ) : null}
        </View>
      ) : (
        <>
          {titleText}
          {value ? (
            <Text variant="note" tone="muted" numberOfLines={1} style={styles.value}>
              {value}
            </Text>
          ) : null}
        </>
      )}
      {trailing}
    </>
  );
  if (!onPress) {
    return (
      <View style={styles.row} testID={testID}>
        {content}
      </View>
    );
  }
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={value ? `${title}, ${value}` : title}
      onPress={onPress}
      testID={testID}
      style={({ pressed }) => [styles.row, pressed && styles.pressed]}>
      {content}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: { padding: space.md + space.xs, gap: space.sm },
  bordered: { borderWidth: 1.5, borderColor: color.border },
  group: {
    backgroundColor: color.surface,
    borderRadius: radius.lg,
    borderWidth: 1.5,
    borderColor: color.border,
    overflow: 'hidden',
  },
  divider: { height: 1, backgroundColor: color.border },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    minHeight: size.controlLarge,
    paddingHorizontal: space.md + space.xs,
    paddingVertical: space.sm,
  },
  title: { flex: 1 },
  value: { flexShrink: 1, maxWidth: '50%' },
  pressed: { backgroundColor: color.surfaceMuted },
});
