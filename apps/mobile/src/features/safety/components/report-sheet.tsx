import { REPORT_CATEGORIES, type ReportBody, type ReportCategory } from '@heloyu/api-client';
import { color, radius, space } from '@heloyu/design-tokens';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { Button, Checkbox, Sheet, Text, TextField } from '@/ui';

import { useReport } from '../data';
import { safetyError } from '../errors';

export type ReportSheetProps = {
  visible: boolean;
  person: { user_id: string; display_name: string } | null;
  onClose: () => void;
  onBlocked?: (userId: string) => void;
  /** Where it happened (an introduction, a room or a hello); a profile when left out. */
  place?: ReportPlace;
};

export type ReportPlace = Pick<ReportBody, 'context' | 'room_id' | 'introduction_id'>;

/** What happened (one category, required), optional words, and whether to block too (SAF-03). */
export function ReportSheet({ visible, person, onClose, onBlocked, place }: ReportSheetProps) {
  const { t } = useTranslation();
  const report = useReport();
  const [category, setCategory] = useState<ReportCategory | null>(null);
  const [details, setDetails] = useState('');
  const [alsoBlock, setAlsoBlock] = useState(true);
  const [problem, setProblem] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const name = person?.display_name ?? '';

  function close() {
    setCategory(null);
    setDetails('');
    setAlsoBlock(true);
    setProblem(null);
    setSent(false);
    onClose();
  }

  function send() {
    if (!person || !category) return;
    setProblem(null);
    const text = details.trim();
    report.mutate(
      {
        ...place,
        user_id: person.user_id,
        category,
        also_block: alsoBlock,
        ...(text ? { details: text } : {}),
      },
      {
        onSuccess: () => {
          setSent(true);
          if (alsoBlock) onBlocked?.(person.user_id);
        },
        onError: (error) => setProblem(safetyError(error, t)),
      },
    );
  }

  return (
    <Sheet visible={visible} onClose={close} title={t('safety.report.title')} testID="report-sheet">
      {sent ? (
        <View style={styles.body}>
          <Text variant="body" accessibilityRole="alert" testID="report-sent">
            {t('safety.report.sent')}
          </Text>
          <Button label={t('safety.report.done')} onPress={close} fullWidth testID="report-done" />
        </View>
      ) : (
        <View style={styles.body}>
          <View accessibilityRole="radiogroup" style={styles.group}>
            {REPORT_CATEGORIES.map((value) => {
              const checked = value === category;
              return (
                <Pressable
                  key={value}
                  accessibilityRole="radio"
                  accessibilityState={{ checked }}
                  onPress={() => setCategory(value)}
                  testID={`report-${value}`}
                  style={({ pressed }) => [
                    styles.option,
                    checked && styles.checked,
                    pressed && styles.pressed,
                  ]}>
                  <Text variant="label" style={styles.label}>
                    {t(`safety.report.categories.${value}`)}
                  </Text>
                  <View style={[styles.radio, checked && styles.radioOn]}>
                    {checked ? <View style={styles.dot} /> : null}
                  </View>
                </Pressable>
              );
            })}
          </View>
          <TextField
            label={t('safety.report.details')}
            value={details}
            onChangeText={setDetails}
            maxLength={1000}
            multiline
            testID="report-details"
          />
          <Checkbox
            checked={alsoBlock}
            onChange={setAlsoBlock}
            label={t('safety.report.alsoBlock', { name })}
            testID="report-also-block"
          />
          {problem ? (
            <Text tone="danger" accessibilityRole="alert" testID="report-error">
              {problem}
            </Text>
          ) : null}
          <Button
            label={t('safety.report.send')}
            disabled={!category}
            loading={report.isPending}
            onPress={send}
            fullWidth
            size="lg"
            testID="report-send"
          />
        </View>
      )}
    </Sheet>
  );
}

const styles = StyleSheet.create({
  body: { gap: space.lg },
  group: { gap: space.sm },
  option: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    minHeight: 52,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: color.controlBorder,
    backgroundColor: color.surface,
  },
  checked: { borderColor: color.text, borderWidth: 2 },
  pressed: { opacity: 0.85 },
  label: { flex: 1 },
  radio: {
    width: 22,
    height: 22,
    borderRadius: radius.full,
    borderWidth: 2,
    borderColor: color.controlBorder,
    alignItems: 'center',
    justifyContent: 'center',
  },
  radioOn: { borderColor: color.text },
  dot: { width: 10, height: 10, borderRadius: radius.full, backgroundColor: color.text },
});
