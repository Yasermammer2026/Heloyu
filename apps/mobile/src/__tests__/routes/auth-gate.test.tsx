import { mockStore, session } from '@/test-support/auth';
import { mockSegments } from '@/test-support/router';

import { ApiError, createApiClient } from '@heloyu/api-client';
import { fireEvent, render, screen } from '@testing-library/react-native';

import AppLayout from '@/app/(app)/_layout';
import AuthLayout from '@/app/(auth)/_layout';
import EntryGate from '@/app/index';
import { resetSessionForTests, startSession, useSession } from '@/features/auth/session';
import { keys } from '@/features/auth/secure';

jest.mock('@heloyu/api-client', () => {
  const actual = jest.requireActual<typeof import('@heloyu/api-client')>('@heloyu/api-client');
  const refresh = jest.fn();
  return { ...actual, createApiClient: jest.fn(() => ({ refresh })) };
});

const refresh = (jest.mocked(createApiClient).mock.results[0]?.value as { refresh: jest.Mock }).refresh;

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
    ['onboarding', '/home'],
    ['active', '/home'],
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
    await render(<AppLayout />);
    expect(screen.getByText('redirect:/')).toBeOnTheScreen();
  });

  test('accounts without the age check stay on it; others cannot open it', async () => {
    await startSession(session({}, { status: 'pending_eligibility' }));
    mockSegments.current = ['(app)', 'home'];
    await render(<AppLayout />);
    expect(screen.getByText('redirect:/eligibility')).toBeOnTheScreen();
    mockSegments.current = ['(app)', 'eligibility'];
    await render(<AppLayout />);
    expect(screen.getByText('stack')).toBeOnTheScreen();

    await startSession(session({}, { status: 'onboarding' }));
    await render(<AppLayout />);
    expect(screen.getByText('redirect:/home')).toBeOnTheScreen();
    mockSegments.current = ['(app)', 'home'];
    await render(<AppLayout />);
    expect(screen.getByText('stack')).toBeOnTheScreen();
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
