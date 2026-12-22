import { act, fireEvent, render, screen } from '@testing-library/react-native';

import { setLanguage } from '@/providers/i18n';
import { switchToArabic } from '@/test-support/rtl';

import ShowcaseScreen from '../showcase-screen';

jest.mock('@/providers/i18n', () => {
  const actual = jest.requireActual<typeof import('@/providers/i18n')>('@/providers/i18n');
  return { ...actual, setLanguage: jest.fn(() => Promise.resolve()) };
});

test('shows every component group with V3 sample content in English', async () => {
  await render(<ShowcaseScreen />);
  for (const text of ['Design system', 'Bold to call.', 'Meet someone', 'Where’s home?', 'Quiet, for now.']) {
    expect(screen.getAllByText(text).length).toBeGreaterThan(0);
  }
  expect(screen.getByRole('checkbox', { name: 'Food' })).toBeChecked();
  expect(screen.getByRole('switch', { name: 'Spark in my chats' })).not.toBeChecked();
  expect(screen.getByRole('button', { name: 'Who sees Home: Matches' })).toBeOnTheScreen();
  expect(screen.getAllByRole('progressbar', { name: /Step \d of 4/ })).toHaveLength(2);
});

test('shows the introduction and circle pieces; the nav preview moves between places', async () => {
  await render(<ShowcaseScreen />);
  expect(screen.getByRole('image', { name: 'Sam, a test person' })).toBeOnTheScreen();
  expect(screen.getByRole('image', { name: '3 of 5 seats taken' })).toBeOnTheScreen();
  expect(screen.getByRole('button', { name: 'Say hello' })).toBeOnTheScreen();
  expect(screen.getByRole('tab', { name: 'Talk, 2 new' })).not.toBeSelected();
  await fireEvent.press(screen.getByRole('tab', { name: 'Explore' }));
  expect(screen.getByRole('tab', { name: 'Explore' })).toBeSelected();
  expect(screen.getByRole('tab', { name: 'People' })).not.toBeSelected();
}, 20_000);

test('controls respond: chips, mode bubbles, switches, segmented, scope, checkbox, busy button', async () => {
  await render(<ShowcaseScreen />);
  await fireEvent.press(screen.getByRole('checkbox', { name: 'Music' }));
  expect(screen.getByRole('checkbox', { name: 'Music' })).toBeChecked();
  await fireEvent.press(screen.getByRole('checkbox', { name: 'Food' }));
  expect(screen.getByRole('checkbox', { name: 'Food' })).not.toBeChecked();
  await fireEvent.press(screen.getByRole('checkbox', { name: 'Video' }));
  expect(screen.getByRole('checkbox', { name: 'Video' })).toBeChecked();
  await fireEvent.press(screen.getByRole('checkbox', { name: 'Voice' }));
  expect(screen.getByRole('checkbox', { name: 'Voice' })).not.toBeChecked();
  await fireEvent.press(screen.getByRole('switch', { name: 'Spark in my chats' }));
  expect(screen.getByRole('switch', { name: 'Spark in my chats' })).toBeChecked();
  await fireEvent.press(screen.getByRole('switch', { name: 'Quiet hours' }));
  expect(screen.getByRole('switch', { name: 'Quiet hours' })).not.toBeChecked();
  await fireEvent.press(screen.getByRole('radio', { name: 'Women' }));
  expect(screen.getByRole('radio', { name: 'Women' })).toBeChecked();
  await fireEvent.press(screen.getByRole('radio', { name: 'World' }));
  expect(screen.getByRole('radio', { name: 'World' })).toBeChecked();
  await fireEvent.press(screen.getByRole('checkbox', { name: 'I’m 18 or older' }));
  expect(screen.getByRole('checkbox', { name: 'I’m 18 or older' })).not.toBeChecked();
  await fireEvent.press(screen.getByTestId('showcase-busy'));
  expect(screen.getByRole('button', { name: 'Saving' })).toBeBusy();
}, 20_000); // renders the whole design-system screen; slow when the backend suite runs alongside (make check)

test('the name field validates after blur', async () => {
  await render(<ShowcaseScreen />);
  const field = screen.getByTestId('showcase-name');
  await fireEvent(field, 'blur');
  expect(screen.getByRole('alert', { name: 'Please enter a name' })).toBeOnTheScreen();
  await fireEvent.changeText(field, 'Lina');
  expect(screen.queryByRole('alert', { name: 'Please enter a name' })).toBeNull();
  // The always-on offline banner preview is the other alert on the page.
  expect(screen.getByRole('alert', { name: /Offline/ })).toBeOnTheScreen();
});

test('visibility cycles and the sheet picks a tier', async () => {
  await render(<ShowcaseScreen />);
  await fireEvent.press(screen.getByTestId('showcase-visibility'));
  expect(screen.getByRole('button', { name: 'Who sees Home: Close' })).toBeOnTheScreen();
  await fireEvent.press(screen.getByTestId('showcase-visibility'));
  expect(screen.getByRole('button', { name: 'Who sees Home: Hidden' })).toBeOnTheScreen();
  await fireEvent.press(screen.getByTestId('showcase-open-sheet'));
  expect(screen.getByRole('header', { name: 'Who sees this line?' })).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole('button', { name: 'Matches' }));
  expect(screen.queryByRole('header', { name: 'Who sees this line?' })).toBeNull();
  expect(screen.getByRole('button', { name: 'Who sees Home: Matches' })).toBeOnTheScreen();
});

test('the sheet closes without choosing; the dialog opens from its button and the delete row', async () => {
  await render(<ShowcaseScreen />);
  await fireEvent.press(screen.getByTestId('showcase-open-sheet'));
  // "Close" is a visibility tier inside the sheet; the sheet's own control is "Dismiss".
  expect(screen.getByRole('button', { name: 'Close' })).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole('button', { name: 'Dismiss' }));
  expect(screen.queryByTestId('showcase-sheet')).toBeNull();
  await fireEvent.press(screen.getByTestId('showcase-open-dialog'));
  expect(screen.getByRole('header', { name: 'Leave this chat?' })).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole('button', { name: 'Stay' }));
  expect(screen.queryByTestId('showcase-dialog')).toBeNull();
  await fireEvent.press(screen.getByTestId('showcase-delete-row'));
  await fireEvent.press(screen.getByRole('button', { name: 'Leave' }));
  expect(screen.queryByTestId('showcase-dialog')).toBeNull();
});

test('every screen state can be previewed', async () => {
  await render(<ShowcaseScreen />);
  expect(screen.getByTestId('screen-state-empty')).toBeOnTheScreen();
  for (const [label, id] of [
    ['Loading', 'screen-state-loading'],
    ['Offline', 'screen-state-offline'],
    ['Error', 'screen-state-error'],
  ] as const) {
    await fireEvent.press(screen.getByRole('radio', { name: label }));
    expect(screen.getByTestId(id)).toBeOnTheScreen();
  }
  const retry = screen.getAllByRole('button', { name: 'Try again' });
  expect(retry).toHaveLength(2); // the buttons gallery and the error state
  await fireEvent.press(retry[1]!);
  await act(async () => {});
});

test('Arabic: translated content and the language switch offers English', async () => {
  await switchToArabic();
  await render(<ShowcaseScreen />);
  for (const text of ['نظام التصميم', 'عريض للنداء.', 'قابِل شخصاً', 'أين موطنك؟', 'هدوء، حتى الآن.']) {
    expect(screen.getAllByText(text).length).toBeGreaterThan(0);
  }
  expect(screen.getByRole('button', { name: 'من يرى الموطن: التطابقات' })).toBeOnTheScreen();
  await fireEvent.press(screen.getByTestId('showcase-language'));
  expect(setLanguage).toHaveBeenCalledWith('en');
});

test('English: the language switch offers Arabic', async () => {
  await render(<ShowcaseScreen />);
  await fireEvent.press(screen.getByTestId('showcase-language'));
  expect(setLanguage).toHaveBeenCalledWith('ar');
});
