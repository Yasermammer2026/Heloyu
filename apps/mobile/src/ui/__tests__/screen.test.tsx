import { useNetInfo } from '@react-native-community/netinfo';
import { render, screen } from '@testing-library/react-native';
import { Text } from 'react-native';

import { Screen } from '../screen';

const netInfo = jest.mocked(useNetInfo);
const network = (isConnected: boolean) =>
  netInfo.mockReturnValue({
    type: 'wifi',
    isConnected,
    isInternetReachable: isConnected,
    details: null,
  } as unknown as ReturnType<typeof useNetInfo>);

// Regression (UI audit 2026-12, "profile stripe"): the offline banner's padded slot was rendered even
// online, so a paper stripe showed between a coloured status bar and a coloured header (V3 p. 27).
test('online, no space is kept for the offline banner', async () => {
  network(true);
  await render(
    <Screen header={<Text>Lina</Text>} headerColor="#FF6A3D" scrollHeader testID="s">
      <Text>body</Text>
    </Screen>,
  );
  expect(screen.queryByTestId('screen-offline-slot')).toBeNull();
  expect(screen.queryByTestId('offline-banner')).toBeNull();
});

test('offline, the banner shows in its slot', async () => {
  network(false);
  await render(
    <Screen testID="s">
      <Text>body</Text>
    </Screen>,
  );
  expect(screen.getByTestId('screen-offline-slot')).toBeOnTheScreen();
  expect(screen.getByTestId('offline-banner')).toBeOnTheScreen();
});

test('screens can opt out of the banner', async () => {
  network(false);
  await render(
    <Screen offlineBanner={false} testID="s">
      <Text>body</Text>
    </Screen>,
  );
  expect(screen.queryByTestId('offline-banner')).toBeNull();
});
