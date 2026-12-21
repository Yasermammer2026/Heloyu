import type { AppLanguage } from '@heloyu/api-client';
import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '@/lib/api';
import { ListGroup, ListRow, Sheet, Text, TextField } from '@/ui';
import { Search } from '@/ui/icons';

export function useCountries(locale: AppLanguage) {
  return useQuery({
    queryKey: ['countries', locale],
    queryFn: () => api.countries(locale),
    staleTime: 60 * 60_000,
  });
}

function fold(text: string): string {
  return text
    .normalize('NFKD')
    .replace(/\p{Mn}/gu, '')
    .toLocaleLowerCase();
}

export type CountrySheetProps = {
  visible: boolean;
  onClose: () => void;
  onPick: (code: string) => void;
  locale: AppLanguage;
};

/** The self-declared home country for the Country scope: chosen by the person, never their location. */
export function CountrySheet({ visible, onClose, onPick, locale }: CountrySheetProps) {
  const { t } = useTranslation();
  const countries = useCountries(locale);
  const [query, setQuery] = useState('');
  const wanted = fold(query.trim());
  const shown = (countries.data ?? []).filter((c) => !wanted || fold(c.name).includes(wanted)).slice(0, 40);
  return (
    <Sheet
      visible={visible}
      onClose={onClose}
      title={t('onboarding.rhythm.countryTitle')}
      testID="country-sheet">
      <Text tone="muted">{t('onboarding.rhythm.countryBody')}</Text>
      <TextField
        label={t('onboarding.rhythm.countrySearch')}
        hideLabel
        placeholder={t('onboarding.rhythm.countrySearch')}
        icon={Search}
        value={query}
        onChangeText={setQuery}
        autoCorrect={false}
        testID="country-search"
      />
      <ListGroup>
        {shown.map((country) => (
          <ListRow
            key={country.code}
            title={country.name}
            onPress={() => {
              onPick(country.code);
              setQuery('');
            }}
            testID={`country-${country.code}`}
          />
        ))}
      </ListGroup>
    </Sheet>
  );
}
