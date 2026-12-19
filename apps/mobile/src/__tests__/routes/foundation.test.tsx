import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react-native';
import type { ReactNode } from 'react';

import { api } from '@/lib/api';
import { i18n, setLanguage } from '@/providers/i18n';

import FoundationScreen from '@/dev/foundation-screen';

jest.mock('@/lib/api', () => ({ api: { getHealth: jest.fn() } }));
jest.mock('@/providers/i18n', () => {
  const actual = jest.requireActual<typeof import('@/providers/i18n')>('@/providers/i18n');
  return { ...actual, setLanguage: jest.fn(() => Promise.resolve()) };
});

const getHealth = jest.mocked(api.getHealth);

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

beforeEach(async () => {
  await i18n.changeLanguage('en');
  getHealth.mockResolvedValue({ status: 'ok', service: 'heloyu-api', version: '0.1.0' });
});

test('foundation screen renders translated status from the API', async () => {
  await render(<FoundationScreen />, { wrapper });
  expect(await screen.findByText('API: ok')).toBeOnTheScreen();
  expect(screen.getByText('heloyu')).toBeOnTheScreen();
  expect(screen.getByText('Show more. Say less.')).toBeOnTheScreen();
  expect(screen.getByTestId('layout-direction')).toHaveTextContent('Layout: LTR · ltr');
});

test('shows a checking state while the API has not answered', async () => {
  getHealth.mockReturnValue(new Promise(() => {}));
  await render(<FoundationScreen />, { wrapper });
  expect(screen.getByTestId('api-status')).toHaveTextContent('API: checking…');
});

test('shows unreachable when the API call fails', async () => {
  getHealth.mockRejectedValue(new Error('network down'));
  await render(<FoundationScreen />, { wrapper });
  expect(await screen.findByText('API: unreachable')).toBeOnTheScreen();
});

test('the language toggle switches English to Arabic', async () => {
  await render(<FoundationScreen />, { wrapper });
  const toggle = screen.getByRole('button', { name: 'عربي' });
  fireEvent.press(toggle);
  expect(setLanguage).toHaveBeenCalledWith('ar');
});

test('in Arabic the screen is translated and the toggle offers English', async () => {
  await i18n.changeLanguage('ar');
  await render(<FoundationScreen />, { wrapper });
  expect(await screen.findByText('الخادم: يعمل')).toBeOnTheScreen();
  expect(screen.getByTestId('layout-direction')).toHaveTextContent('الاتجاه: LTR · rtl');
  fireEvent.press(screen.getByRole('button', { name: 'English' }));
  expect(setLanguage).toHaveBeenCalledWith('en');
});
