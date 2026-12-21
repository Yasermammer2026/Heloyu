import { tone as tones } from '@heloyu/design-tokens';
import { useTranslation } from 'react-i18next';

import { Button, Screen, Text } from '@/ui';

import { useCampus } from '../data';
import { CampusHeader } from './campus-header';
import { useCampusReturn } from './campus-screen';

/** After verifying: what Campus means, in words that never promise identity or safety (SAF-05). */
export function CampusDoneScreen() {
  const { t } = useTranslation();
  const { finish } = useCampusReturn();
  const campus = useCampus();
  const name = campus.data?.membership?.university.name ?? '';
  return (
    <Screen
      header={<CampusHeader title={t('campus.done.title')} backLabel={t('ui.back')} />}
      headerColor={tones.sun.background}
      footer={
        <Button
          label={t('campus.done.continue')}
          size="lg"
          fullWidth
          chevron
          onPress={finish}
          testID="campus-done"
        />
      }
      testID="campus-done-screen">
      <Text variant="title">{name}</Text>
      <Text>{t('campus.done.body', { name })}</Text>
    </Screen>
  );
}
