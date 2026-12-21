import { mockStore, session } from '@/test-support/auth';
import { mockSegments } from '@/test-support/router';

import { ApiError, createApiClient } from '@heloyu/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import type { ReactNode } from 'react';

import AppLayout from '@/app/(app)/_layout';
import AuthLayout from '@/app/(auth)/_layout';
import EntryGate from '@/app/index';
import { resetSessionForTests, startSession, useSession } from '@/features/auth/session';
import { keys } from '@/features/auth/secure';
import { LARGER_TEXT_SCALE, useTextScale } from '@/ui';

jest.mock('@heloyu/api-client', () => {
  const actual = jest.requireActual<typeof import('@heloyu/api-client')>('@heloyu/api-client');
  const refresh = jest.fn();
  const settings = jest.fn(async () => ({ larger_text: false }));
  const attributeInvite = jest.fn(async () => undefined);
  return { ...actual, createApiClient: jest.fn(() => ({ refresh, settings, attributeInvite })) };
});

const client = jest.mocked(createApiClient).mock.results[0]?.value as {
  refresh: jest.Mock;
  settings: jest.Mock;
};
const refresh = client.refresh;

/** The signed-in layout reads settings (larger text), so it needs the query client the app provides. */
function withQueries({ children }: { children: ReactNode }) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  return <QueryClientProvider client={queries}>{children}</QueryClientProvider>;
}

beforeEach(() => resetSessionForTests());

describe('entry gate', () => {
  test('shows a loading state while the session is restored', async () => {
    await render(<EntryGate />);
    expect(screen.getByTestId('screen-state-loading')).toBeOnTheScreen();
  });

  test('signed out → welcome', async () => {
    useSession.setState({ phase: 'signedOut' });
    await render(<EntryGate />);
    expect(screen.getByText('redirect:/welcome')).toBeOnTheScreen();
  });

  test.each([
    ['pending_eligibility', '/eligibility'],
    ['onboarding', '/onboarding'],
    ['active', '/home'],
    ['restricted', '/restricted'],
    ['deletion_pending', '/deletion'],
  ] as const)('signed in with status %s → %s', async (status, href) => {
    await startSession(session({}, { status }));
    await render(<EntryGate />);
    expect(screen.getByText(`redirect:${href}`)).toBeOnTheScreen();
  });

  test('offline at launch offers a retry that restores the session', async () => {
    mockStore.set(keys.refreshToken, 'refresh-0');
    useSession.setState({ phase: 'offline' });
    refresh.mockResolvedValue(session());
    await render(<EntryGate />);
    expect(screen.getByTestId('screen-state-offline')).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'Try again' }));
    expect(useSession.getState().phase).toBe('signedIn');
  });
});

describe('route groups', () => {
  test('an active account gets its saved "Larger text" across the app', async () => {
    client.settings.mockResolvedValueOnce({ larger_text: true });
    await startSession(session({}, { status: 'active' }));
    mockSegments.current = ['(app)', 'home'];
    try {
      await render(<AppLayout />, { wrapper: withQueries });
      await waitFor(() => expect(useTextScale.getState().scale).toBe(LARGER_TEXT_SCALE));
    } finally {
      useTextScale.getState().setLarger(false);
    }
  });

  test('signed-out screens send signed-in people to the gate', async () => {
    useSession.setState({ phase: 'signedOut' });
    await render(<AuthLayout />);
    expect(screen.getByText('stack')).toBeOnTheScreen();
    await startSession(session());
    await render(<AuthLayout />);
    expect(screen.getByText('redirect:/')).toBeOnTheScreen();
  });

  test('signed-in screens require a session', async () => {
    useSession.setState({ phase: 'signedOut' });
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('redirect:/')).toBeOnTheScreen();
  });

  test('accounts without the age check stay on it; others cannot open it', async () => {
    await startSession(session({}, { status: 'pending_eligibility' }));
    mockSegments.current = ['(app)', 'home'];
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('redirect:/eligibility')).toBeOnTheScreen();
    mockSegments.current = ['(app)', 'eligibility'];
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('stack')).toBeOnTheScreen();

    await startSession(session({}, { status: 'active' }));
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('redirect:/home')).toBeOnTheScreen();
    mockSegments.current = ['(app)', 'home'];
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('stack')).toBeOnTheScreen();
  });

  test('onboarding accounts stay in onboarding until the promise; active accounts cannot go back', async () => {
    await startSession(session({}, { status: 'onboarding' }));
    mockSegments.current = ['(app)', 'home'];
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('redirect:/onboarding')).toBeOnTheScreen();
    mockSegments.current = ['(app)', 'eligibility'];
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('redirect:/onboarding')).toBeOnTheScreen();
    mockSegments.current = ['(app)', 'onboarding', 'rhythm'];
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('stack')).toBeOnTheScreen();
    mockSegments.current = ['(app)', 'campus', 'code']; // Campus (p. 8) is offered from p. 6 and after the promise
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('stack')).toBeOnTheScreen();

    await startSession(session({}, { status: 'active' }));
    mockSegments.current = ['(app)', 'onboarding', 'rhythm'];
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('redirect:/home')).toBeOnTheScreen();
    mockSegments.current = ['(app)', 'campus'];
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('stack')).toBeOnTheScreen();
  });

  test.each([
    ['restricted', '/restricted', 'restricted'],
    ['deletion_pending', '/deletion', 'deletion'],
  ] as const)('a %s account keeps only %s', async (status, href, segment) => {
    await startSession(session({}, { status }));
    for (const where of [['home'], ['profile'], ['onboarding', 'rhythm'], ['campus'], ['eligibility']]) {
      mockSegments.current = ['(app)', ...where];
      await render(<AppLayout />, { wrapper: withQueries });
      expect(screen.getByText(`redirect:${href}`)).toBeOnTheScreen();
    }
    mockSegments.current = ['(app)', segment];
    await render(<AppLayout />, { wrapper: withQueries });
    expect(screen.getByText('stack')).toBeOnTheScreen();
  });

  test('once the restriction or deletion ends, its screen sends people back to the gate', async () => {
    await startSession(session({}, { status: 'active' }));
    for (const segment of ['restricted', 'deletion']) {
      mockSegments.current = ['(app)', segment];
      await render(<AppLayout />, { wrapper: withQueries });
      expect(screen.getByText('redirect:/')).toBeOnTheScreen();
    }
  });

  test('a refused session at launch ends on the welcome screen', async () => {
    mockStore.set(keys.refreshToken, 'refresh-0');
    refresh.mockRejectedValue(new ApiError(401, 'session_revoked', 'x'));
    const { restoreSession } =
      jest.requireActual<typeof import('@/features/auth/session')>('@/features/auth/session');
    await restoreSession();
    await render(<EntryGate />);
    expect(screen.getByText('redirect:/welcome')).toBeOnTheScreen();
  });
});
