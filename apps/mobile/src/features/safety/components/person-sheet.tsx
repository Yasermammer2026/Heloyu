import { color, radius, space } from '@heloyu/design-tokens';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { Button, Sheet, Text } from '@/ui';
import { Ban, Flag, type IconComponent } from '@/ui/icons';

import { useBlock } from '../data';
import { safetyError } from '../errors';
import { ReportSheet, type ReportPlace } from './report-sheet';

type Action = 'block' | 'report';

export type PersonSheetProps = {
  visible: boolean;
  person: { user_id: string; display_name: string } | null;
  onClose: () => void;
  /** Called after a block (or a report that also blocked), so the caller can hide the person. */
  onBlocked?: (userId: string) => void;
  /** Where the person was met, attached to a report (an introduction, a room or a hello). */
  place?: ReportPlace;
};

/** What someone can do about another person (V3 p. 19 pattern): pick an action on a tile, read what it does,
 * then confirm with the one big button. Block and Report here; in a room, Mute and Leave sit beside them in "Your call". */
export function PersonSheet({ visible, person, onClose, onBlocked, place }: PersonSheetProps) {
  const { t } = useTranslation();
  const [action, setAction] = useState<Action>('block');
  const [reporting, setReporting] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const block = useBlock();
  const name = person?.display_name ?? '';

  function close() {
    setProblem(null);
    setAction('block');
    onClose();
  }

  function confirm() {
    if (!person) return;
    if (action === 'report') {
      setReporting(true);
      return;
    }
    setProblem(null);
    block.mutate(person.user_id, {
      onSuccess: () => {
        onBlocked?.(person.user_id);
        close();
      },
      onError: (error) => setProblem(safetyError(error, t)),
    });
  }

  const tiles: { value: Action; icon: IconComponent; label: string }[] = [
    { value: 'report', icon: Flag, label: t('safety.person.report', { name }) },
    { value: 'block', icon: Ban, label: t('safety.person.block', { name }) },
  ];
  return (
    <>
      <Sheet
        visible={visible && !reporting}
        onClose={close}
        title={t('safety.person.title', { name })}
        testID="person-sheet">
        <View style={styles.body}>
          <View accessibilityRole="radiogroup" style={styles.grid}>
            {tiles.map(({ value, icon: Icon, label }) => {
              const selected = value === action;
              return (
                <Pressable
                  key={value}
                  accessibilityRole="radio"
                  accessibilityState={{ checked: selected }}
                  accessibilityLabel={label}
                  onPress={() => setAction(value)}
                  testID={`person-${value}`}
                  style={({ pressed }) => [
                    styles.tile,
                    selected && styles.selected,
                    pressed && styles.pressed,
                  ]}>
                  <Icon size={24} color={selected ? color.surface : color.text} />
                  <Text variant="label" color={selected ? color.surface : color.text} align="center">
                    {label}
                  </Text>
                </Pressable>
              );
            })}
          </View>
          <Text variant="body" testID="person-note">
            {action === 'block' ? t('safety.person.blockNote') : t('safety.person.reportNote')}
          </Text>
          {problem ? (
            <Text tone="danger" accessibilityRole="alert" testID="person-error">
              {problem}
            </Text>
          ) : null}
          <Button
            label={
              action === 'block' ? t('safety.person.block', { name }) : t('safety.person.report', { name })
            }
            variant={action === 'block' ? 'danger' : 'primary'}
            loading={block.isPending}
            onPress={confirm}
            fullWidth
            size="lg"
            testID="person-confirm"
          />
        </View>
      </Sheet>
      <ReportSheet
        visible={visible && reporting}
        person={person}
        onClose={() => {
          setReporting(false);
          close();
        }}
        onBlocked={onBlocked}
        place={place}
      />
    </>
  );
}

const styles = StyleSheet.create({
  body: { gap: space.lg },
  grid: { flexDirection: 'row', gap: space.md },
  tile: {
    flex: 1,
    minHeight: 112,
    alignItems: 'center',
    justifyContent: 'center',
    gap: space.sm,
    padding: space.md,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: color.controlBorder,
    backgroundColor: color.surface,
  },
  selected: { backgroundColor: color.text, borderColor: color.text },
  pressed: { opacity: 0.85 },
});
