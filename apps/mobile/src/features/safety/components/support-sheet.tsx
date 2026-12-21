import { SUPPORT_TOPICS, type SupportTopic } from '@heloyu/api-client';
import { space } from '@heloyu/design-tokens';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Button, ChipGroup, Sheet, Text, TextField } from '@/ui';

import { useAskSupport } from '../data';
import { safetyError } from '../errors';

/** A message to the Heloyu team; open to restricted accounts too. */
export function SupportSheet({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const { t } = useTranslation();
  const ask = useAskSupport();
  const [topic, setTopic] = useState<SupportTopic>('account');
  const [message, setMessage] = useState('');
  const [problem, setProblem] = useState<string | null>(null);
  const [sent, setSent] = useState(false);

  function close() {
    setMessage('');
    setProblem(null);
    setSent(false);
    onClose();
  }

  return (
    <Sheet visible={visible} onClose={close} title={t('safety.support.title')} testID="support-sheet">
      <View style={styles.body}>
        {sent ? (
          <Text variant="body" accessibilityRole="alert" testID="support-sent">
            {t('safety.support.sent')}
          </Text>
        ) : (
          <>
            <ChipGroup
              label={t('safety.support.topic')}
              options={SUPPORT_TOPICS.map((value) => ({ value, label: t(`safety.support.topics.${value}`) }))}
              value={topic}
              onChange={setTopic}
              testID="support-topic"
            />
            <TextField
              label={t('safety.support.message')}
              value={message}
              onChangeText={setMessage}
              maxLength={2000}
              multiline
              testID="support-message"
            />
            {problem ? (
              <Text tone="danger" accessibilityRole="alert" testID="support-error">
                {problem}
              </Text>
            ) : null}
            <Button
              label={t('safety.support.send')}
              disabled={message.trim().length === 0}
              loading={ask.isPending}
              onPress={() => {
                setProblem(null);
                ask.mutate(
                  { topic, message: message.trim() },
                  { onSuccess: () => setSent(true), onError: (error) => setProblem(safetyError(error, t)) },
                );
              }}
              fullWidth
              testID="support-send"
            />
          </>
        )}
      </View>
    </Sheet>
  );
}

const styles = StyleSheet.create({ body: { gap: space.lg } });
