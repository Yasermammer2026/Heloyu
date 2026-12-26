import { space } from '@heloyu/design-tokens';
import { StyleSheet, useWindowDimensions, View } from 'react-native';

import { Button, type ButtonVariant } from './button';
import type { IconComponent } from './icons';
import { Text } from './text';
import { LARGE_TEXT_SCALE } from './theme';

export type Choice = {
  label: string;
  onPress: () => void;
  testID?: string;
  icon?: IconComponent;
  disabled?: boolean;
  loading?: boolean;
};

export type ChoicePairProps = {
  /** The quiet choice (e.g. "Not now"), first in reading order. */
  quiet: Choice;
  /** The main choice (e.g. "Say hello"). */
  main: Choice;
  mainVariant?: ButtonVariant;
  /** One line under the pair, e.g. the time left in words. */
  note?: string;
  testID?: string;
};

/**
 * Two choices of equal size and equal ease (V3 p. 11 "Not now" / "Say hello"; the AI choice). Neither is
 * pre-selected. Side by side at normal text sizes; stacked, main first, when the text is large.
 */
export function ChoicePair({ quiet, main, mainVariant = 'you', note, testID }: ChoicePairProps) {
  const { fontScale } = useWindowDimensions();
  const stacked = fontScale >= LARGE_TEXT_SCALE;
  const button = (choice: Choice, variant: ButtonVariant) => (
    <View style={stacked ? styles.stackedItem : styles.item}>
      <Button
        label={choice.label}
        onPress={choice.onPress}
        variant={variant}
        size="lg"
        icon={choice.icon}
        disabled={choice.disabled}
        loading={choice.loading}
        fullWidth
        testID={choice.testID}
      />
    </View>
  );
  return (
    <View testID={testID} style={styles.wrap}>
      <View style={stacked ? styles.stacked : styles.row}>
        {stacked ? button(main, mainVariant) : button(quiet, 'secondary')}
        {stacked ? button(quiet, 'secondary') : button(main, mainVariant)}
      </View>
      {note ? (
        <Text variant="note" tone="muted" align="center">
          {note}
        </Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  // Full width wherever it sits: Screen's footer is a row, where it would otherwise shrink to its labels.
  wrap: { gap: space.sm, width: '100%' },
  row: { flexDirection: 'row', gap: space.sm },
  item: { flex: 1 },
  stacked: { gap: space.sm },
  stackedItem: { alignSelf: 'stretch' },
});
