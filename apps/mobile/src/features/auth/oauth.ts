import type { ApiClient, AppLanguage, Session } from '@heloyu/api-client';
import { ApiError } from '@heloyu/api-client';
import * as Crypto from 'expo-crypto';
import * as WebBrowser from 'expo-web-browser';

import { base64Url, randomToken } from './secure';

export const OAUTH_REDIRECT = 'heloyu://auth/callback';

/** One query parameter from a callback URL (no dependence on the platform's URL support). */
export function queryParam(url: string, name: string): string | null {
  const query = url.split('#', 1)[0]?.split('?')[1] ?? '';
  for (const pair of query.split('&')) {
    const [key, value = ''] = pair.split('=');
    if (key && decodeURIComponent(key) === name) return decodeURIComponent(value.replace(/\+/g, ' '));
  }
  return null;
}

/** PKCE (RFC 7636): a random verifier and its S256 challenge. */
export async function pkcePair(): Promise<{ verifier: string; challenge: string }> {
  const verifier = randomToken(32);
  const digest = await Crypto.digest(Crypto.CryptoDigestAlgorithm.SHA256, new TextEncoder().encode(verifier));
  return { verifier, challenge: base64Url(new Uint8Array(digest)) };
}

export class OAuthCancelled extends Error {
  constructor() {
    super('OAuth sign-in was cancelled');
    this.name = 'OAuthCancelled';
  }
}

/**
 * Browser sign-in with an external provider: the API returns the provider URL, the system browser
 * returns to heloyu://auth/callback?code=…, and the API exchanges the code with our PKCE verifier.
 * Provider secrets stay on the server; the app only ever sees a one-time code.
 */
export async function signInWithProvider(
  api: Pick<ApiClient, 'oauthAuthorize' | 'oauthExchange'>,
  provider: string,
  language: AppLanguage,
): Promise<Session> {
  const { verifier, challenge } = await pkcePair();
  const { authorize_url } = await api.oauthAuthorize(provider, challenge);
  const result = await WebBrowser.openAuthSessionAsync(authorize_url, OAUTH_REDIRECT);
  if (result.type !== 'success') throw new OAuthCancelled();
  // GoTrue returns ?code=… on success, ?error=… when the provider or the person refused.
  const code = queryParam(result.url, 'code');
  if (!code) throw new ApiError(400, 'oauth_failed', 'No authorisation code returned');
  return api.oauthExchange({ auth_code: code, code_verifier: verifier, language });
}
