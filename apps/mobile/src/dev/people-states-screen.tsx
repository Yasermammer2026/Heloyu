import { useLocalSearchParams, useRouter } from 'expo-router';
import { space } from '@heloyu/design-tokens';
import { StyleSheet, View } from 'react-native';

import { Button, Screen, Text } from '@/ui';

import { PEOPLE_STATES, PeopleStateView } from './people-states';

/** The list of Phase 4 states (development only), each opening the real screen with fictional data. */
export function PeopleStatesScreen() {
  const router = useRouter();
  return (
    <Screen testID="people-states">
      <Text variant="display" accessibilityRole="header">
        Phase 4 states
      </Text>
      <Text tone="muted">Fictional people only. Nothing here reaches the API.</Text>
      <View style={styles.list}>
        {PEOPLE_STATES.map((state) => (
          <Button
            key={state.key}
            label={state.title}
            variant="secondary"
            onPress={() => router.push(`/people-state/${state.key}`)}
            testID={`open-state-${state.key}`}
          />
        ))}
      </View>
    </Screen>
  );
}

export function PeopleStateScreen() {
  const { key } = useLocalSearchParams<{ key: string }>();
  const state = PEOPLE_STATES.find((entry) => entry.key === key);
  if (!state)
    return (
      <Screen testID="people-state-missing">
        <Text>No such state.</Text>
      </Screen>
    );
  return <PeopleStateView key={state.key} state={state} />;
}

const styles = StyleSheet.create({ list: { gap: space.xs } });
