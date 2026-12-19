import type { LegalKind } from '@heloyu/api-client';
import { space } from '@heloyu/design-tokens';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { ActivityIndicator, ScrollView, StyleSheet, useWindowDimensions } from 'react-native';

import { api } from '@/lib/api';
import { Sheet, Text } from '@/ui';

import { errorMessage } from '../errors';
import { useAppLanguage } from '../use-language';

export type LegalSheetProps = { kind: LegalKind | null; onClose: () => void };

/** Shows the current Terms, Privacy notice or Community rules in the UI language. */
export function LegalSheet({ kind, onClose }: LegalSheetProps) {
  const { t } = useTranslation();
  const language = useAppLanguage();
  const { height } = useWindowDimensions();
  const document = useQuery({
    queryKey: ['legal', kind, language],
    queryFn: () => api.legal(kind ?? 'terms', language),
    enabled: kind !== null,
  });
  return (
    <Sheet visible={kind !== null} onClose={onClose} title={document.data?.title ?? ''} testID="legal-sheet">
      {document.isPending ? (
        <ActivityIndicator />
      ) : document.isError ? (
        <Text tone="danger">{errorMessage(document.error, t)}</Text>
      ) : (
        <ScrollView style={{ maxHeight: height * 0.6 }} contentContainerStyle={styles.body}>
          {document.data.is_draft ? (
            <Text variant="note" tone="danger" testID="legal-draft">
              {t('auth.legal.draft')}
            </Text>
          ) : null}
          <Text>{document.data.body}</Text>
        </ScrollView>
      )}
    </Sheet>
  );
}

const styles = StyleSheet.create({ body: { gap: space.sm, paddingBottom: space.md } });
