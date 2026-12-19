import { mockStore, session } from '@/test-support/auth';

import { ApiError, createApiClient } from '@heloyu/api-client';

import { keys } from '../secure';
import {
  endSession,
  refreshSession,
  resetSessionForTests,
  restoreSession,
  startSession,
  tokenSource,
  updateAccount,
  useSession,
} from '../session';

jest.mock('@heloyu/api-client', () => {
  const actual = jest.requireActual<typeof import('@heloyu/api-client')>('@heloyu/api-client');
  const refresh = jest.fn();
  return { ...actual, createApiClient: jest.fn(() => ({ refresh })) };
});

const refresh = (jest.mocked(createApiClient).mock.results[0]?.value as { refresh: jest.Mock }).refresh;

beforeEach(() => {
  resetSessionForTests();
  refresh.mockReset();
});

test('a new session keeps the refresh token in the keystore and the access token in memory only', async () => {
  await startSession(session());
  expect(mockStore.get(keys.refreshToken)).toBe('refresh-1');
  expect([...mockStore.values()]).not.toContain('access-1');
  await expect(tokenSource.accessToken()).resolves.toBe('access-1');
  expect(useSession.getState()).toMatchObject({ phase: 'signedIn', account: { email: 'ada@example.com' } });
});

test('without a stored refresh token the app starts signed out', async () => {
  await restoreSession();
  expect(useSession.getState().phase).toBe('signedOut');
  expect(refresh).not.toHaveBeenCalled();
});

test('a stored refresh token restores and rotates the session', async () => {
  mockStore.set(keys.refreshToken, 'refresh-0');
  refresh.mockResolvedValue(session({ access_token: 'access-2', refresh_token: 'refresh-2' }));
  await restoreSession();
  expect(refresh).toHaveBeenCalledWith('refresh-0');
  expect(mockStore.get(keys.refreshToken)).toBe('refresh-2');
  expect(useSession.getState().phase).toBe('signedIn');
  await expect(tokenSource.accessToken()).resolves.toBe('access-2');
});

test('a refused refresh signs out and forgets the token', async () => {
  mockStore.set(keys.refreshToken, 'refresh-0');
  refresh.mockRejectedValue(new ApiError(401, 'session_revoked', 'x'));
  await restoreSession();
  expect(useSession.getState().phase).toBe('signedOut');
  expect(mockStore.has(keys.refreshToken)).toBe(false);
});

test.each([
  ['offline', new ApiError(0, 'network_error', 'x')],
  ['server down', new ApiError(503, 'auth_unavailable', 'x')],
  ['unexpected', new Error('boom')],
])('when %s at launch the token is kept and the app offers a retry', async (_, error) => {
  mockStore.set(keys.refreshToken, 'refresh-0');
  refresh.mockRejectedValue(error);
  await restoreSession();
  expect(useSession.getState().phase).toBe('offline');
  expect(mockStore.get(keys.refreshToken)).toBe('refresh-0');
});

test('concurrent refreshes share one request, so a rotated token is never reused', async () => {
  mockStore.set(keys.refreshToken, 'refresh-0');
  let resolve!: (value: unknown) => void;
  refresh.mockReturnValue(new Promise((r) => (resolve = r)));
  const first = tokenSource.refresh();
  const second = tokenSource.refresh();
  resolve(session({ access_token: 'access-3', refresh_token: 'refresh-3' }));
  await expect(Promise.all([first, second])).resolves.toEqual(['access-3', 'access-3']);
  expect(refresh).toHaveBeenCalledTimes(1);
  // A later refresh starts a new request.
  refresh.mockResolvedValue(session({ access_token: 'access-4', refresh_token: 'refresh-4' }));
  await expect(refreshSession()).resolves.toBe('access-4');
  expect(refresh).toHaveBeenLastCalledWith('refresh-3');
});

test('the token source reports a failed refresh as signed out (null) instead of throwing', async () => {
  await expect(tokenSource.refresh()).resolves.toBeNull(); // nothing stored
  mockStore.set(keys.refreshToken, 'refresh-0');
  refresh.mockRejectedValue(new ApiError(0, 'network_error', 'x'));
  await expect(tokenSource.refresh()).resolves.toBeNull();
});

test('signing out clears local state even when the API cannot be reached', async () => {
  await startSession(session());
  const signOut = jest.fn().mockRejectedValue(new ApiError(0, 'network_error', 'x'));
  await endSession(signOut, true);
  expect(signOut).toHaveBeenCalledWith(true);
  expect(useSession.getState()).toEqual({ phase: 'signedOut', account: null });
  expect(mockStore.has(keys.refreshToken)).toBe(false);
  await expect(tokenSource.accessToken()).resolves.toBeNull();
});

test('account updates replace the cached account', async () => {
  await startSession(session({}, { status: 'pending_eligibility' }));
  updateAccount({ ...useSession.getState().account!, status: 'onboarding' });
  expect(useSession.getState().account?.status).toBe('onboarding');
});
