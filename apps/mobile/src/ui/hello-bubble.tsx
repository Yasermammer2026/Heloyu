import { space, tone as tones, type PersonTone } from '@heloyu/design-tokens';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { BidiText, Text } from './text';
import { bubbleCorners, type BubbleTail } from './theme';

export type HelloBubbleProps = {
  /** The person's own words (≤ 140 characters), isolated so mixed scripts can't reorder the layout. */
  text: string;
  tone?: PersonTone;
  /** Who said it, shown small above the words (for rooms with several hellos). */
  author?: string;
  tail?: BubbleTail;
  /** Large for the introduction hero; regular in rooms and previews. */
  size?: 'regular' | 'large';
  style?: StyleProp<ViewStyle>;
  testID?: string;
};

/** A hello as a real speech bubble in the speaker's colour (V3 pp. 11, 14). */
export function HelloBubble({
  text,
  tone = 'partner',
  author,
  tail = 'bottomStart',
  size = 'regular',
  style,
  testID,
}: HelloBubbleProps) {
  const palette = tones[tone];
  const large = size === 'large';
  return (
    <View
      testID={testID}
      style={[
        styles.bubble,
        bubbleCorners(tail),
        { backgroundColor: palette.background, padding: large ? space.lg : space.md },
        style,
      ]}>
      {author ? (
        <Text variant="note" color={palette.foreground} numberOfLines={1}>
          {author}
        </Text>
      ) : null}
      <BidiText
        text={text}
        variant={large ? 'headline' : 'body'}
        weight={large ? 500 : 400}
        color={palette.foreground}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  bubble: { alignSelf: 'flex-start', maxWidth: '92%', gap: space.xs },
});
