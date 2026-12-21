import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react-native';
import type { ReactNode } from 'react';

import DevLayout from '@/app/(dev)/_layout';
import FoundationRoute from '@/app/(dev)/foundation';
import SafetyDemoRoute from '@/app/(dev)/safety-demo';
import ShowcaseRoute from '@/app/(dev)/showcase';
import FoundationScreen from '@/dev/foundation-screen';
import { api } from '@/lib/api';
import { devToolsEnabled } from '@/lib/dev-tools';

const mockPush = jest.fn();
jest.mock('expo-router', () => {
  const { Text: RNText } = jest.requireActual<typeof import('react-native')>('react-native');
  return {
    Redirect: ({ href }: { href: string }) => <RNText>{`redirect:${href}`}</RNText>,
    Stack: () => <RNText>dev-stack</RNText>,
    useRouter: () => ({ push: mockPush }),
  };
});
jest.mock('@/lib/dev-tools', () => ({ devToolsEnabled: jest.fn(() => true) }));
jest.mock('@/dev/showcase-screen', () => {
  const { Text: RNText } = jest.requireActual<typeof import('react-native')>('react-native');
  return { __esModule: true, default: () => <RNText>showcase</RNText> };
});
jest.mock('@/dev/safety-demo-screen', () => {
  const { Text: RNText } = jest.requireActual<typeof import('react-native')>('react-native');
  return { __esModule: true, default: () => <RNText>safety-demo</RNText> };
});
jest.mock('@/lib/api', () => ({ api: { getHealth: jest.fn(() => new Promise(() => {})) } }));

const enabled = jest.mocked(devToolsEnabled);

function wrapper({ children }: { children: ReactNode }) {
  // No retries and no garbage-collection timer, so no timers outlive the test.
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

describe('development builds', () => {
  test('the dev group and the showcase route render', async () => {
    await render(<DevLayout />);
    expect(screen.getByText('dev-stack')).toBeOnTheScreen();
    await render(<ShowcaseRoute />);
    expect(screen.getByText('showcase')).toBeOnTheScreen();
  });

  test('the foundation screen links to the showcase', async () => {
    await render(<FoundationScreen />, { wrapper });
    await fireEvent.press(screen.getByRole('button', { name: 'Design system' }));
    expect(mockPush).toHaveBeenCalledWith('/showcase');
    expect(api.getHealth).toHaveBeenCalled();
  });
});

describe('production builds', () => {
  beforeEach(() => enabled.mockReturnValue(false));

  test('the dev group and the showcase route redirect home', async () => {
    await render(<DevLayout />);
    expect(screen.getByText('redirect:/')).toBeOnTheScreen();
    expect(screen.queryByText('dev-stack')).toBeNull();
    await render(<ShowcaseRoute />);
    expect(screen.getByText('redirect:/')).toBeOnTheScreen();
    expect(screen.queryByText('showcase')).toBeNull();
  });

  test('the foundation screen has no showcase link', async () => {
    await render(<FoundationScreen />, { wrapper });
    expect(screen.queryByTestId('open-showcase')).toBeNull();
  });
});

describe('foundation route', () => {
  test('renders in development builds and redirects home in production', async () => {
    enabled.mockReturnValue(true);
    await render(<FoundationRoute />, { wrapper });
    expect(screen.getByTestId('api-status')).toBeOnTheScreen();
    enabled.mockReturnValue(false);
    await render(<FoundationRoute />, { wrapper });
    expect(screen.getByText('redirect:/')).toBeOnTheScreen();
  });

  test('an emptied foundation module (production bundle) redirects', async () => {
    enabled.mockReturnValue(true);
    jest.resetModules();
    jest.doMock('@/dev/foundation-screen', () => ({ __esModule: true, default: undefined }));
    const { default: Route } =
      jest.requireActual<typeof import('@/app/(dev)/foundation')>('@/app/(dev)/foundation');
    await render(<Route />);
    expect(screen.getByText('redirect:/')).toBeOnTheScreen();
  });
});

test('an emptied showcase module (production bundle) redirects even if the guard were bypassed', async () => {
  enabled.mockReturnValue(true);
  jest.resetModules();
  jest.doMock('@/dev/showcase-screen', () => ({ __esModule: true, default: undefined }));
  const { default: Route } =
    jest.requireActual<typeof import('@/app/(dev)/showcase')>('@/app/(dev)/showcase');
  await render(<Route />);
  expect(screen.getByText('redirect:/')).toBeOnTheScreen();
});

describe('safety demo route (fictional people, Phase 3.7)', () => {
  test('renders in development builds and redirects home in production', async () => {
    enabled.mockReturnValue(true);
    await render(<SafetyDemoRoute />);
    expect(screen.getByText('safety-demo')).toBeOnTheScreen();
    enabled.mockReturnValue(false);
    await render(<SafetyDemoRoute />);
    expect(screen.getByText('redirect:/')).toBeOnTheScreen();
    expect(screen.queryByText('safety-demo')).toBeNull();
  });

  test('an emptied safety demo module (production bundle) redirects even if the guard were bypassed', async () => {
    enabled.mockReturnValue(true);
    jest.resetModules();
    jest.doMock('@/dev/safety-demo-screen', () => ({ __esModule: true, default: undefined }));
    const { default: Route } =
      jest.requireActual<typeof import('@/app/(dev)/safety-demo')>('@/app/(dev)/safety-demo');
    await render(<Route />);
    expect(screen.getByText('redirect:/')).toBeOnTheScreen();
  });
});
