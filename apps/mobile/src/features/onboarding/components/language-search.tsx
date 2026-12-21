import type { AppLanguage, CatalogueLanguage } from '@heloyu/api-client';
import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '@/lib/api';
import { ListGroup, ListRow, Text } from '@/ui';

/** The query after the person pauses typing, so search doesn't fire on every keystroke. */
export function useDebounced(value: string, delayMs = 250): string {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return settled;
}

export function useLanguageSearch(query: string, locale: AppLanguage) {
  const q = useDebounced(query.trim());
  return useQuery({
    queryKey: ['language-search', q, locale],
    queryFn: () => api.searchLanguages({ q, locale, limit: 20 }),
    enabled: q.length > 0,
  });
}

export type LanguageResultsProps = {
  query: string;
  locale: AppLanguage;
  onPick: (language: CatalogueLanguage) => void;
  exclude?: readonly string[];
  testID?: string;
};

/** Search results as rows: own name, interface name, and "Waiting list" where matching isn't open. */
export function LanguageResults({ query, locale, onPick, exclude = [], testID }: LanguageResultsProps) {
  const { t } = useTranslation();
  const results = useLanguageSearch(query, locale);
  const items = (results.data?.items ?? []).filter((item) => !exclude.includes(item.code));
  if (results.isFetched && items.length === 0) {
    return (
      <Text tone="muted" accessibilityLiveRegion="polite" testID={testID ? `${testID}-empty` : undefined}>
        {t('onboarding.languages.noResults', { query: query.trim() })}
      </Text>
    );
  }
  return (
    <ListGroup testID={testID}>
      {items.map((item) => (
        <ListRow
          key={item.code}
          title={item.native_name === item.name ? item.name : `${item.native_name} · ${item.name}`}
          value={item.matching_status === 'open' ? undefined : t('onboarding.languages.waitlist')}
          onPress={() => onPick(item)}
          testID={`language-result-${item.code}`}
        />
      ))}
    </ListGroup>
  );
}
