import { space } from '@heloyu/design-tokens';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Screen, Text, useNavBarSpace } from '@/ui';
import { ExploreArt } from '@/ui/illustrations';

/** Explore (brief 5.3.11): one finished page that says honestly what is coming. No fake cards. */
export function ExploreScreen() {
  const { t } = useTranslation();
  const navSpace = useNavBarSpace();
  return (
    <Screen testID="explore-screen">
      <Text variant="display" accessibilityRole="header">
        {t('people.explore.title')}
      </Text>
      <View style={styles.body}>
        <ExploreArt width={260} testID="explore-art" />
        <Text variant="headline" align="center">
          {t('people.explore.body')}
        </Text>
        <Text tone="muted" align="center">
          {t('people.explore.note')}
        </Text>
      </View>
      <View style={{ height: navSpace }} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  body: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: space.md,
    paddingVertical: space.xxl,
  },
});
