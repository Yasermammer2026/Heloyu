import { color, palette, space } from '@heloyu/design-tokens';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { BidiText, Text } from './text';
import { bubbleCorners } from './theme';

export type ChatPromptProps = {
  question: string;
  /** The person's answer, shown as their own (tangerine) bubble. */
  answer?: string;
  optional?: boolean;
  /** Custom answer area, e.g. a photo picker or chips, shown in place of the answer bubble. */
  children?: ReactNode;
  testID?: string;
};

/** V3 p. 5: Heloyu asks in ink bubbles, the person answers in their own colour. */
export function ChatPrompt({ question, answer, optional = false, children, testID }: ChatPromptProps) {
  const { t } = useTranslation();
  return (
    <View style={styles.root} testID={testID}>
      <View style={[styles.bubble, styles.question, bubbleCorners('bottomStart')]}>
        <Text tone="inverse" weight={500}>
          {question}
          {optional ? <Text color={palette.pebble}>{`  ${t('ui.optional')}`}</Text> : null}
        </Text>
      </View>
      {answer ? (
        <View style={[styles.bubble, styles.answer, bubbleCorners('bottomEnd')]}>
          {/* V3 p. 5: answers sit at the end of their bubble, whatever their script. */}
          <BidiText text={answer} weight={500} style={styles.answerText} />
        </View>
      ) : null}
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { gap: space.sm },
  bubble: { maxWidth: '85%', paddingHorizontal: space.md, paddingVertical: space.sm + space.xxs },
  question: { alignSelf: 'flex-start', backgroundColor: color.text },
  answer: { alignSelf: 'flex-end', backgroundColor: color.you, minWidth: '40%' },
  // Logical end: React Native swaps right and left in Arabic.
  answerText: { textAlign: 'right' },
});
