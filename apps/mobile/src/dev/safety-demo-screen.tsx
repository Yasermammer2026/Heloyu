import type { FictionalPerson } from '@heloyu/api-client';
import { space } from '@heloyu/design-tokens';
import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { api } from '@/lib/api';
import { PersonSheet, safetyError } from '@/features/safety';
import { Avatar, Button, Card, IconButton, Screen, Text } from '@/ui';
import { Ellipsis } from '@/ui/icons';

/** Development builds only (src/dev is dropped from production bundles; the route also redirects): fictional people to try the V3 p. 19 sheet on.
 * Heloyu has no directory of real people, and none is added for this. */
export default function SafetyDemoScreen() {
  const { t } = useTranslation();
  const [people, setPeople] = useState<FictionalPerson[]>([]);
  const [open, setOpen] = useState<FictionalPerson | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const create = useMutation({
    mutationFn: () => api.fictionalPeople(),
    onSuccess: setPeople,
    onError: (error) => setProblem(safetyError(error, t)),
  });
  return (
    <Screen testID="safety-demo">
      <View style={styles.body}>
        <Text variant="title">{t('safety.demo.title')}</Text>
        <Text variant="note" tone="muted">
          {t('safety.demo.intro')}
        </Text>
        {people.map((person) => (
          <Card key={person.user_id} testID={`demo-person-${person.display_name}`}>
            <View style={styles.row}>
              <Avatar name={person.display_name} size={44} />
              <Text variant="label" style={styles.name}>
                {person.display_name}
              </Text>
              <IconButton
                icon={Ellipsis}
                accessibilityLabel={t('safety.person.more', { name: person.display_name })}
                onPress={() => setOpen(person)}
                testID={`demo-more-${person.display_name}`}
              />
            </View>
          </Card>
        ))}
        {problem ? (
          <Text tone="danger" accessibilityRole="alert">
            {problem}
          </Text>
        ) : null}
        <Button
          label={t('safety.demo.create')}
          variant="secondary"
          loading={create.isPending}
          onPress={() => {
            setProblem(null);
            create.mutate();
          }}
          testID="demo-create"
        />
        <PersonSheet
          visible={open !== null}
          person={open}
          onClose={() => setOpen(null)}
          onBlocked={(id) => setPeople((current) => current.filter((person) => person.user_id !== id))}
        />
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  body: { gap: space.md },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  name: { flex: 1 },
});
