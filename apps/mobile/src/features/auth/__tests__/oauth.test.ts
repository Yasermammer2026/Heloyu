import { session, sha256Base64Url } from '@/test-support/auth';

import { ApiError, type OAuthExchangeBody } from '@heloyu/api-client';
import * as WebBrowser from 'expo-web-browser';

import { OAUTH_REDIRECT, OAuthCancelled, pkcePair, queryParam, signInWithProvider } from '../oauth';
import { base64Url, deviceBinding } from '../secure';

const openAuthSession = jest.mocked(WebBrowser.openAuthSessionAsync);

function fakeApi() {
  return {
    oauthAuthorize: jest.fn(async (_provider: string, _challenge: string) => ({
      authorize_url: 'http://localhost:9999/authorize?provider=google',
    })),
    oauthExchange: jest.fn(async (_body: OAuthExchangeBody) => session()),
  };
}

test('PKCE: a 43-character verifier and its S256 challenge (RFC 7636)', async () => {
  const { verifier, challenge } = await pkcePair();
  expect(verifier).toMatch(/^[A-Za-z0-9_-]{43}$/);
  expect(challenge).toBe(sha256Base64Url(verifier));
  expect((await pkcePair()).verifier).not.toBe(verifier);
});

test('base64url has no padding or URL-unsafe characters', () => {
  expect(base64Url(new Uint8Array([251, 255, 254]))).toBe('-__-');
});

test('the device binding is created once and then reused', async () => {
  const first = await deviceBinding();
  expect(first).toMatch(/^[A-Za-z0-9_-]{43}$/);
  await expect(deviceBinding()).resolves.toBe(first);
});

test('a provider sign-in exchanges the callback code with the PKCE verifier', async () => {
  const api = fakeApi();
  openAuthSession.mockResolvedValue({ type: 'success', url: `${OAUTH_REDIRECT}?code=abc123` });
  await expect(signInWithProvider(api, 'google', 'ar')).resolves.toMatchObject({ access_token: 'access-1' });
  const challenge = api.oauthAuthorize.mock.calls[0]?.[1];
  expect(api.oauthAuthorize).toHaveBeenCalledWith('google', expect.stringMatching(/^[A-Za-z0-9_-]{43}$/));
  expect(openAuthSession).toHaveBeenCalledWith(
    'http://localhost:9999/authorize?provider=google',
    OAUTH_REDIRECT,
  );
  const exchanged = api.oauthExchange.mock.calls[0]?.[0];
  expect(exchanged?.auth_code).toBe('abc123');
  expect(exchanged?.language).toBe('ar');
  expect(sha256Base64Url(exchanged?.code_verifier ?? '')).toBe(challenge);
});

test('closing the browser is a cancellation, not an error', async () => {
  const api = fakeApi();
  openAuthSession.mockResolvedValue({ type: 'cancel' as WebBrowser.WebBrowserResultType });
  await expect(signInWithProvider(api, 'google', 'en')).rejects.toBeInstanceOf(OAuthCancelled);
  expect(api.oauthExchange).not.toHaveBeenCalled();
});

test('a callback without a code (provider refused) fails as oauth_failed', async () => {
  const api = fakeApi();
  openAuthSession.mockResolvedValue({ type: 'success', url: `${OAUTH_REDIRECT}?error=access_denied` });
  await expect(signInWithProvider(api, 'google', 'en')).rejects.toMatchObject({ code: 'oauth_failed' });
  await expect(signInWithProvider(api, 'google', 'en')).rejects.toBeInstanceOf(ApiError);
});

test('query parameters are read with decoding, ignoring fragments and other keys', () => {
  expect(queryParam('heloyu://auth/callback?state=x&code=a%2Fb+c#frag', 'code')).toBe('a/b c');
  expect(queryParam('heloyu://auth/callback?code=', 'code')).toBe('');
  expect(queryParam('heloyu://auth/callback', 'code')).toBeNull();
  expect(queryParam('heloyu://auth/callback?error=denied&&', 'code')).toBeNull();
});
