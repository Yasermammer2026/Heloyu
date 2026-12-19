import { render, screen } from '@testing-library/react-native';
import { reloadAppAsync } from 'expo';
import * as SplashScreen from 'expo-splash-screen';

import { i18n } from '@/providers/i18n';
import * as i18nModule from '@/providers/i18n';
import { useAppFonts } from '@/ui/fonts';

import RootLayout from '@/app/_layout';

jest.mock('expo-router', () => {
  const { Text: RNText } = jest.requireActual<typeof import('react-native')>('react-native');
  return { Stack: () => <RNText>stack</RNText> };
});
jest.mock('expo-splash-screen', () => ({ preventAutoHideAsync: jest.fn(), hideAsync: jest.fn() }));
jest.mock('@/ui/fonts', () => ({ useAppFonts: jest.fn(() => true) }));

test('loading the root layout holds the splash screen', () => {
  jest.isolateModules(() => {
    const splash = jest.requireMock<typeof SplashScreen>('expo-splash-screen');
    jest.requireActual('@/app/_layout');
    expect(splash.preventAutoHideAsync).toHaveBeenCalledTimes(1);
    expect(splash.hideAsync).not.toHaveBeenCalled();
  });
});

test('renders the navigator inside the app providers once fonts are ready, then hides the splash', async () => {
  await render(<RootLayout />);
  expect(screen.getByText('stack')).toBeOnTheScreen();
  expect(SplashScreen.hideAsync).toHaveBeenCalled();
  expect(reloadAppAsync).not.toHaveBeenCalled();
});

test('renders nothing and keeps the splash while fonts load', async () => {
  jest.mocked(useAppFonts).mockReturnValue(false);
  await render(<RootLayout />);
  expect(screen.queryByText('stack')).toBeNull();
  expect(SplashScreen.hideAsync).not.toHaveBeenCalled();
});

test('reloads on launch when the language needs the other layout direction', async () => {
  await i18n.changeLanguage('ar');
  const sync = jest.spyOn(i18nModule, 'syncLayoutDirection').mockReturnValue(true);
  await render(<RootLayout />);
  expect(sync).toHaveBeenCalledWith('ar');
  expect(reloadAppAsync).toHaveBeenCalledWith('Layout direction changed');
});
