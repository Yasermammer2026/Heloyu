import { fireEvent, render, screen } from '@testing-library/react-native';

import '@/providers/i18n';

import PlacesLayout from '@/app/(app)/(places)/_layout';

const mockReplace = jest.fn();
const mockPath = { current: '/home' };
jest.mock('expo-router', () => {
  const { Text } = jest.requireActual<typeof import('react-native')>('react-native');
  return {
    Slot: () => <Text>place</Text>,
    usePathname: () => mockPath.current,
    useRouter: () => ({ replace: mockReplace }),
  };
});

beforeEach(() => {
  mockReplace.mockReset();
  mockPath.current = '/home';
});

test('People, Talk and Explore sit under one floating bar that marks where you are', async () => {
  await render(<PlacesLayout />);
  expect(screen.getByText('place')).toBeOnTheScreen();
  expect(screen.getByRole('tab', { name: 'People' })).toBeSelected();
  await fireEvent.press(screen.getByRole('tab', { name: 'Talk' }));
  expect(mockReplace).toHaveBeenCalledWith('/talk');
  await fireEvent.press(screen.getByRole('tab', { name: 'Explore' }));
  expect(mockReplace).toHaveBeenLastCalledWith('/explore');
});

test('the current place is not navigated to again, and Talk has no invented badge', async () => {
  mockPath.current = '/talk';
  await render(<PlacesLayout />);
  expect(screen.getByRole('tab', { name: 'Talk' })).toBeSelected();
  expect(screen.queryByTestId('nav-talk-badge')).toBeNull();
  await fireEvent.press(screen.getByRole('tab', { name: 'Talk' }));
  expect(mockReplace).not.toHaveBeenCalled();
  mockPath.current = '/explore';
  await screen.rerender(<PlacesLayout />);
  expect(screen.getByRole('tab', { name: 'Explore' })).toBeSelected();
  await fireEvent.press(screen.getByRole('tab', { name: 'People' }));
  expect(mockReplace).toHaveBeenCalledWith('/home');
});
