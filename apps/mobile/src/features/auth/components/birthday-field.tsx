import { space } from '@heloyu/design-tokens';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Text, TextField } from '@/ui';

import type { DateParts } from '../validation';

export type BirthdayFieldProps = {
  value: DateParts;
  onChange: (value: DateParts) => void;
  error?: string | undefined;
};

/**
 * Date of birth as three short number fields (day, month, year): typeable with any keyboard,
 * readable by screen readers, and mirrored in Arabic. Only used to confirm 18+.
 */
export function BirthdayField({ value, onChange, error }: BirthdayFieldProps) {
  const { t } = useTranslation();
  const part = (key: keyof DateParts, max: number) => (
    <View style={key === 'year' ? styles.year : styles.short}>
      <TextField
        label={t(`auth.signUp.${key}`)}
        value={value[key]}
        onChangeText={(text) =>
          onChange({ ...value, [key]: text.replace(/[^\d\u0660-\u0669\u06F0-\u06F9]/g, '') })
        }
        keyboardType="number-pad"
        maxLength={max}
        showCount={false}
        autoComplete={
          key === 'year' ? 'birthdate-year' : key === 'month' ? 'birthdate-month' : 'birthdate-day'
        }
        importantForAutofill="yes"
        testID={`birthday-${key}`}
      />
    </View>
  );
  return (
    <View style={styles.wrapper} accessibilityRole="none" accessibilityLabel={t('auth.signUp.birthday')}>
      <Text variant="label">{t('auth.signUp.birthday')}</Text>
      <View style={styles.row}>
        {part('day', 2)}
        {part('month', 2)}
        {part('year', 4)}
      </View>
      <Text
        variant="note"
        tone={error ? 'danger' : 'muted'}
        accessibilityRole={error ? 'alert' : undefined}
        testID="birthday-message">
        {error ?? t('auth.signUp.birthdayHelp')}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: { gap: space.xs },
  row: { flexDirection: 'row', gap: space.sm },
  short: { flex: 1 },
  year: { flex: 1.6 },
});
