import type { AppLanguage, CatalogueLanguage } from '@heloyu/api-client';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { Sheet, TextField } from '@/ui';
import { Search } from '@/ui/icons';

import { LanguageResults } from './language-search';

export type SpokenSheetProps = {
  visible: boolean;
  onClose: () => void;
  onPick: (language: CatalogueLanguage) => void;
  locale: AppLanguage;
  exclude: readonly string[];
};

/** Add a language the person speaks: search in any script, pick a row. */
export function SpokenSheet({ visible, onClose, onPick, locale, exclude }: SpokenSheetProps) {
  const { t } = useTranslation();
  const [query, setQuery] = useState('');
  function close() {
    setQuery('');
    onClose();
  }
  return (
    <Sheet
      visible={visible}
      onClose={close}
      title={t('onboarding.languages.addSpoken')}
      testID="spoken-sheet">
      <TextField
        label={t('onboarding.languages.searchLabel')}
        hideLabel
        placeholder={t('onboarding.languages.search')}
        icon={Search}
        value={query}
        onChangeText={setQuery}
        autoCorrect={false}
        testID="spoken-search"
      />
      {query.trim() ? (
        <LanguageResults
          query={query}
          locale={locale}
          exclude={exclude}
          onPick={(language) => {
            onPick(language);
            close();
          }}
          testID="spoken-results"
        />
      ) : null}
    </Sheet>
  );
}
