import { render, screen } from '@testing-library/react-native';
import { reloadAppAsync } from 'expo';

import { i18n } from '@/providers/i18n';
import * as i18nModule from '@/providers/i18n';

import RootLayout from '../_layout';

jest.mock('expo-router', () => {
  const { Text: RNText } = jest.requireActual<typeof import('react-native')>('react-native');
  return { Stack: () => <RNText>stack</RNText> };
});

test('renders the navigator inside the app providers', async () => {
  await render(<RootLayout />);
  expect(screen.getByText('stack')).toBeOnTheScreen();
  expect(reloadAppAsync).not.toHaveBeenCalled();
});

test('reloads on launch when the language needs the other layout direction', async () => {
  await i18n.changeLanguage('ar');
  const sync = jest.spyOn(i18nModule, 'syncLayoutDirection').mockReturnValue(true);
  await render(<RootLayout />);
  expect(sync).toHaveBeenCalledWith('ar');
  expect(reloadAppAsync).toHaveBeenCalledWith('Layout direction changed');
  await i18n.changeLanguage('en');
});
