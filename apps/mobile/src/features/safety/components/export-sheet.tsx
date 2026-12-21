import { space } from '@heloyu/design-tokens';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Linking, StyleSheet, View } from 'react-native';

import { Button, ScreenState, Sheet, Text } from '@/ui';
import { Download } from '@/ui/icons';

import { exportDownloadUrl, useExport, useRequestExport } from '../data';
import { safetyError } from '../errors';
import { formatDateTime } from '../format';

/** "Download my data" (V3 p. 27): prepare a copy, then download it in the browser through a one-time link. */
export function ExportSheet({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const status = useExport(visible);
  const request = useRequestExport();
  const [opening, setOpening] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function download() {
    setProblem(null);
    setOpening(true);
    try {
      await Linking.openURL(await exportDownloadUrl());
    } catch (error) {
      setProblem(safetyError(error, t));
    } finally {
      setOpening(false);
    }
  }

  const data = status.data;
  let body;
  if (status.isError) {
    body = <ScreenState kind="error" onRetry={() => void status.refetch()} />;
  } else if (!data) {
    body = <ScreenState kind="loading" />;
  } else if (data.status === 'ready' && data.expires_at) {
    body = (
      <>
        <Text variant="body" testID="export-ready">
          {t('safety.export.ready', { time: formatDateTime(data.expires_at, i18n.language) })}
        </Text>
        <Button
          label={t('safety.export.download')}
          icon={Download}
          loading={opening}
          onPress={() => void download()}
          fullWidth
          testID="export-download"
        />
        <Text variant="note" tone="muted">
          {t('safety.export.note')}
        </Text>
      </>
    );
  } else if (data.status === 'pending') {
    body = (
      <Text variant="body" accessibilityRole="alert" testID="export-pending">
        {t('safety.export.pending')}
      </Text>
    );
  } else {
    body = (
      <>
        {data.status === 'failed' || data.status === 'expired' ? (
          <Text variant="body" testID={`export-${data.status}`}>
            {t(`safety.export.${data.status}`)}
          </Text>
        ) : null}
        <Button
          label={t('safety.export.start')}
          loading={request.isPending}
          onPress={() => {
            setProblem(null);
            request.mutate(undefined, { onError: (error) => setProblem(safetyError(error, t)) });
          }}
          fullWidth
          testID="export-start"
        />
      </>
    );
  }
  return (
    <Sheet visible={visible} onClose={onClose} title={t('safety.export.title')} testID="export-sheet">
      <View style={styles.body}>
        <Text variant="body">{t('safety.export.intro')}</Text>
        {body}
        {problem ? (
          <Text tone="danger" accessibilityRole="alert" testID="export-error">
            {problem}
          </Text>
        ) : null}
      </View>
    </Sheet>
  );
}

const styles = StyleSheet.create({ body: { gap: space.lg } });
