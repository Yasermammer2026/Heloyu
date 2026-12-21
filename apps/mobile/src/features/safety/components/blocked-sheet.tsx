import { space } from '@heloyu/design-tokens';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Button, ScreenState, Sheet, Text } from '@/ui';
import { SafetyArt } from '@/ui/illustrations';

import { useBlocks, useUnblock } from '../data';
import { safetyError } from '../errors';

/** The people this person blocked, with Unblock (V3 p. 27 "Blocked"). */
export function BlockedSheet({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const { t } = useTranslation();
  const blocks = useBlocks(visible);
  const unblock = useUnblock();
  const [problem, setProblem] = useState<string | null>(null);

  let body;
  if (blocks.isError) {
    body = <ScreenState kind="error" onRetry={() => void blocks.refetch()} />;
  } else if (!blocks.data) {
    body = <ScreenState kind="loading" />;
  } else if (blocks.data.length === 0) {
    body = (
      <View style={styles.empty}>
        <SafetyArt width={144} testID="blocked-empty-art" />
        <Text variant="body" tone="muted" testID="blocked-empty">
          {t('safety.blocked.empty')}
        </Text>
      </View>
    );
  } else {
    body = blocks.data.map((person) => {
      const name = person.display_name ?? t('safety.blocked.someone');
      return (
        <View key={person.user_id} style={styles.row} testID={`blocked-${person.user_id}`}>
          <Text variant="label" style={styles.name}>
            {name}
          </Text>
          <Button
            label={t('safety.blocked.unblock')}
            accessibilityLabel={t('safety.blocked.unblockLabel', { name })}
            variant="secondary"
            loading={unblock.isPending && unblock.variables === person.user_id}
            onPress={() => {
              setProblem(null);
              unblock.mutate(person.user_id, { onError: (error) => setProblem(safetyError(error, t)) });
            }}
            testID={`unblock-${person.user_id}`}
          />
        </View>
      );
    });
  }
  return (
    <Sheet visible={visible} onClose={onClose} title={t('safety.blocked.title')} testID="blocked-sheet">
      <View style={styles.body}>
        {body}
        {problem ? (
          <Text tone="danger" accessibilityRole="alert">
            {problem}
          </Text>
        ) : null}
      </View>
    </Sheet>
  );
}

const styles = StyleSheet.create({
  body: { gap: space.md },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  name: { flex: 1 },
  empty: { gap: space.sm, alignItems: 'center' },
});
