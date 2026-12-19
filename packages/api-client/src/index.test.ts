import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ApiError, createApiClient, type TokenSource } from './index.ts';

const json = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers });
const respond = (status: number, body: unknown): typeof fetch =>
  (async () => json(status, body)) as typeof fetch;

const account = {
  id: 'a1',
  email: 'a@example.com',
  status: 'onboarding',
  language: 'en',
  created_at: '2026-12-19T10:00:00Z',
};
const session = { access_token: 'at', refresh_token: 'rt', token_type: 'bearer', expires_in: 900, account };
const apiError = (code: string, fields?: Record<string, string[]>) => ({
  error: { code, message: 'nope', request_id: 'req-1', ...(fields ? { fields } : {}) },
});

interface Call {
  url: string;
  init: RequestInit | undefined;
}
function recorder(...responses: Response[]) {
  const calls: Call[] = [];
  const fetchSpy = (async (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    return responses.shift() ?? json(500, {});
  }) as typeof fetch;
  return { calls, fetchSpy };
}

test('getHealth parses a healthy response', async () => {
  const client = createApiClient({
    baseUrl: 'http://api.test/',
    fetch: respond(200, { status: 'ok', service: 'heloyu-api', version: '0.1.0' }),
  });
  assert.deepEqual(await client.getHealth(), { status: 'ok', service: 'heloyu-api', version: '0.1.0' });
});

test('HTTP failures become ApiError with the API code, fields and request id', async () => {
  const client = createApiClient({
    baseUrl: 'http://api.test',
    fetch: respond(422, apiError('validation_failed', { date_of_birth: ['under_minimum_age'] })),
  });
  await assert.rejects(
    client.register({
      email: 'a@example.com',
      password: 'p',
      date_of_birth: '2010-01-01',
      terms_version: 'v',
      privacy_version: 'v',
      accept_terms: true,
      language: 'en',
      device_binding: 'b',
    }),
    (error: unknown) =>
      error instanceof ApiError &&
      error.status === 422 &&
      error.code === 'validation_failed' &&
      error.fields.date_of_birth?.[0] === 'under_minimum_age' &&
      error.requestId === 'req-1',
  );
});

test('rate limits expose Retry-After and non-JSON errors still become ApiError', async () => {
  const limited = createApiClient({
    baseUrl: 'http://api.test',
    fetch: (async () => json(429, apiError('rate_limited'), { 'Retry-After': '42' })) as typeof fetch,
  });
  await assert.rejects(
    limited.signIn({ email: 'a@example.com', password: 'x' }),
    (error: unknown) =>
      error instanceof ApiError && error.code === 'rate_limited' && error.retryAfterSeconds === 42,
  );
  const html = createApiClient({
    baseUrl: 'http://api.test',
    fetch: (async () => new Response('<html>', { status: 502 })) as typeof fetch,
  });
  await assert.rejects(
    html.getHealth(),
    (error: unknown) => error instanceof ApiError && error.code === 'http_error',
  );
});

test('an unexpected payload is rejected', async () => {
  const client = createApiClient({ baseUrl: 'http://api.test', fetch: respond(200, { status: 'down' }) });
  await assert.rejects(
    client.getHealth(),
    (error: unknown) => error instanceof ApiError && error.code === 'bad_response',
  );
});

test('requests send JSON bodies to normalised URLs', async () => {
  const { calls, fetchSpy } = recorder(json(200, session));
  await createApiClient({ baseUrl: 'http://api.test///', fetch: fetchSpy }).signIn({
    email: 'a@example.com',
    password: 'pw',
  });
  assert.equal(calls[0]?.url, 'http://api.test/v1/auth/sign-in');
  assert.equal(calls[0]?.init?.method, 'POST');
  assert.deepEqual(calls[0]?.init?.headers, {
    Accept: 'application/json',
    'Content-Type': 'application/json',
  });
  assert.equal(calls[0]?.init?.body, JSON.stringify({ email: 'a@example.com', password: 'pw' }));
  assert.ok(calls[0]?.init?.signal instanceof AbortSignal);
});

test('auth options list the sign-in providers the API offers', async () => {
  const options = { providers: ['google'], minimum_age: 18, password_min_length: 10 };
  const { calls, fetchSpy } = recorder(json(200, options));
  assert.deepEqual(
    await createApiClient({ baseUrl: 'http://api.test', fetch: fetchSpy }).authOptions(),
    options,
  );
  assert.equal(calls[0]?.url, 'http://api.test/v1/auth/options');
});

test('path and query parameters are encoded', async () => {
  const { calls, fetchSpy } = recorder(
    json(200, { authorize_url: 'http://auth/authorize' }),
    json(200, { kind: 'terms', version: 'v', locale: 'ar', title: 't', body: 'b', is_draft: true }),
  );
  const client = createApiClient({ baseUrl: 'http://api.test', fetch: fetchSpy });
  await client.oauthAuthorize('google', 'c'.repeat(43));
  await client.legal('terms', 'ar');
  assert.equal(
    calls[0]?.url,
    `http://api.test/v1/auth/oauth/google/authorize?code_challenge=${'c'.repeat(43)}`,
  );
  assert.equal(calls[1]?.url, 'http://api.test/v1/legal/terms?locale=ar');
});

test('network failures and timeouts become ApiError', async () => {
  const failing = (async () => {
    throw new TypeError('network down');
  }) as typeof fetch;
  await assert.rejects(
    createApiClient({ baseUrl: 'http://api.test', fetch: failing }).getHealth(),
    (error: unknown) => error instanceof ApiError && error.code === 'network_error' && error.status === 0,
  );
  const slow = (async () => {
    throw new DOMException('timed out', 'TimeoutError');
  }) as typeof fetch;
  await assert.rejects(
    createApiClient({ baseUrl: 'http://api.test', fetch: slow }).getHealth(),
    (error: unknown) => error instanceof ApiError && error.code === 'timeout',
  );
});

function tokens(access: string | null, refreshed: string | null): TokenSource & { refreshes: number } {
  const source = {
    refreshes: 0,
    accessToken: async () => access,
    refresh: async () => {
      source.refreshes += 1;
      return refreshed;
    },
  };
  return source;
}

test('authenticated calls send the bearer token', async () => {
  const { calls, fetchSpy } = recorder(json(200, account));
  const me = await createApiClient({
    baseUrl: 'http://api.test',
    fetch: fetchSpy,
    tokens: tokens('at', null),
  }).me();
  assert.equal(me.id, 'a1');
  assert.equal((calls[0]?.init?.headers as Record<string, string>).Authorization, 'Bearer at');
});

test('an expired token is refreshed once and the call retried', async () => {
  const { calls, fetchSpy } = recorder(json(401, apiError('token_expired')), json(200, account));
  const source = tokens('old', 'new');
  await createApiClient({ baseUrl: 'http://api.test', fetch: fetchSpy, tokens: source }).me();
  assert.equal(source.refreshes, 1);
  assert.equal((calls[1]?.init?.headers as Record<string, string>).Authorization, 'Bearer new');
});

test('other 401s, failed refreshes and missing tokens are not retried', async () => {
  const revoked = recorder(json(401, apiError('session_revoked')));
  const source = tokens('old', 'new');
  await assert.rejects(
    createApiClient({ baseUrl: 'http://api.test', fetch: revoked.fetchSpy, tokens: source }).me(),
    (error: unknown) => error instanceof ApiError && error.code === 'session_revoked',
  );
  assert.equal(source.refreshes, 0);

  const expired = recorder(json(401, apiError('token_expired')));
  await assert.rejects(
    createApiClient({
      baseUrl: 'http://api.test',
      fetch: expired.fetchSpy,
      tokens: tokens('old', null),
    }).me(),
    (error: unknown) => error instanceof ApiError && error.code === 'token_expired',
  );

  await assert.rejects(
    createApiClient({
      baseUrl: 'http://api.test',
      fetch: respond(200, account),
      tokens: tokens(null, null),
    }).me(),
    (error: unknown) => error instanceof ApiError && error.code === 'unauthenticated',
  );
  await assert.rejects(
    createApiClient({ baseUrl: 'http://api.test', fetch: respond(200, account) }).me(),
    (error: unknown) => error instanceof ApiError && error.status === 401,
  );
});

test('sign-out returns nothing on 204 and every auth helper hits its endpoint', async () => {
  const { calls, fetchSpy } = recorder(
    new Response(null, { status: 204 }),
    json(202, { status: 'accepted' }),
    json(200, session),
    json(200, session),
    json(200, session),
    json(200, session),
    json(200, account),
    json(200, account),
  );
  const client = createApiClient({ baseUrl: 'http://api.test', fetch: fetchSpy, tokens: tokens('at', null) });
  assert.equal(await client.signOut(true), undefined);
  await client.forgotPassword({ email: 'a@example.com', device_binding: 'b', language: 'ar' });
  await client.resetPassword({
    email: 'a@example.com',
    code: '123456',
    new_password: 'x',
    device_binding: 'b',
  });
  await client.verify({ email: 'a@example.com', code: '123456', device_binding: 'b' });
  await client.refresh('rt');
  await client.oauthExchange({ auth_code: 'c', code_verifier: 'v', language: 'en' });
  await client.updateMe({ language: 'ar' });
  await client.confirmEligibility({ date_of_birth: '1990-01-01', terms_version: 'v', privacy_version: 'v' });
  assert.deepEqual(
    calls.map((call) => `${call.init?.method} ${new URL(call.url).pathname}`),
    [
      'POST /v1/auth/sign-out',
      'POST /v1/auth/password/forgot',
      'POST /v1/auth/password/reset',
      'POST /v1/auth/verify',
      'POST /v1/auth/refresh',
      'POST /v1/auth/oauth/exchange',
      'PATCH /v1/me',
      'POST /v1/me/eligibility',
    ],
  );
  assert.equal(calls[0]?.init?.body, JSON.stringify({ everywhere: true }));
});
