import type { Consent } from '@heloyu/api-client';
import { space } from '@heloyu/design-tokens';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Button, Card, ScreenState, Sheet, Text } from '@/ui';

import { useConsents, useRevokeConsent } from '../data';
import { safetyError } from '../errors';
import { formatDate } from '../format';

/** Every consent given, when, and when withdrawn (SAF-07). Optional ones can be withdrawn here; the ones
 * using Heloyu rests on say how to leave instead. */
export function ConsentsSheet({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const consents = useConsents(visible);
  const revoke = useRevokeConsent();
  const [problem, setProblem] = useState<string | null>(null);

  function row(consent: Consent, index: number) {
    const active = consent.revoked_at === null;
    return (
      <Card key={`${consent.kind}-${index}`} testID={`consent-${consent.kind}-${index}`}>
        <View style={styles.row}>
          <Text variant="label">{t(`safety.consents.kinds.${consent.kind}`)}</Text>
          <Text variant="note" tone="muted">
            {t('safety.consents.given', { date: formatDate(consent.granted_at, i18n.language) })}
            {consent.version ? ` · ${consent.version}` : ''}
          </Text>
          {consent.revoked_at ? (
            <Text variant="note" tone="muted">
              {t('safety.consents.withdrawn', { date: formatDate(consent.revoked_at, i18n.language) })}
            </Text>
          ) : null}
          {consent.optional && active ? (
            <Button
              label={t('safety.consents.withdraw')}
              variant="secondary"
              loading={revoke.isPending && revoke.variables === consent.kind}
              onPress={() => {
                setProblem(null);
                revoke.mutate(consent.kind, { onError: (error) => setProblem(safetyError(error, t)) });
              }}
              testID={`withdraw-${consent.kind}`}
            />
          ) : null}
          {!consent.optional ? (
            <Text variant="note" tone="muted">
              {t('safety.consents.core')}
            </Text>
          ) : null}
        </View>
      </Card>
    );
  }

  let body;
  if (consents.isError) body = <ScreenState kind="error" onRetry={() => void consents.refetch()} />;
  else if (!consents.data) body = <ScreenState kind="loading" />;
  else body = consents.data.map(row);
  return (
    <Sheet visible={visible} onClose={onClose} title={t('safety.consents.title')} testID="consents-sheet">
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

const styles = StyleSheet.create({ body: { gap: space.md }, row: { gap: space.xs } });
