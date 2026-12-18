import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ApiError, createApiClient } from './index.ts';

const respond = (status: number, body: unknown): typeof fetch =>
  (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;

test('getHealth parses a healthy response', async () => {
  const client = createApiClient({
    baseUrl: 'http://api.test/',
    fetch: respond(200, { status: 'ok', service: 'heloyu-api', version: '0.1.0' }),
  });
  assert.deepEqual(await client.getHealth(), { status: 'ok', service: 'heloyu-api', version: '0.1.0' });
});

test('getHealth raises ApiError on HTTP failure', async () => {
  const client = createApiClient({ baseUrl: 'http://api.test', fetch: respond(503, {}) });
  await assert.rejects(
    client.getHealth(),
    (error: unknown) => error instanceof ApiError && error.status === 503,
  );
});

test('getHealth rejects an unexpected payload', async () => {
  const client = createApiClient({ baseUrl: 'http://api.test', fetch: respond(200, { status: 'down' }) });
  await assert.rejects(client.getHealth());
});

test('base URL trailing slashes are normalised and JSON is requested', async () => {
  const calls: { url: string; init: RequestInit | undefined }[] = [];
  const fetchSpy = (async (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    return new Response(JSON.stringify({ status: 'ok', service: 's', version: 'v' }), { status: 200 });
  }) as typeof fetch;
  await createApiClient({ baseUrl: 'http://api.test///', fetch: fetchSpy }).getHealth();
  assert.equal(calls[0]?.url, 'http://api.test/health');
  assert.deepEqual(calls[0]?.init?.headers, { Accept: 'application/json' });
  assert.ok(calls[0]?.init?.signal instanceof AbortSignal);
});

test('getHealth propagates network failures', async () => {
  const failing = (async () => {
    throw new TypeError('network down');
  }) as typeof fetch;
  await assert.rejects(
    createApiClient({ baseUrl: 'http://api.test', fetch: failing }).getHealth(),
    /network down/,
  );
});

test('getHealth times out a request that never answers', async () => {
  const hanging = ((_url: string, init?: RequestInit) =>
    new Promise<Response>((_resolve, reject) => {
      init?.signal?.addEventListener('abort', () => reject(init.signal?.reason));
    })) as typeof fetch;
  await assert.rejects(
    createApiClient({ baseUrl: 'http://api.test', fetch: hanging, timeoutMs: 20 }).getHealth(),
    (error: unknown) => error instanceof DOMException && error.name === 'TimeoutError',
  );
});

test('getHealth rejects a non-JSON body', async () => {
  const html = (async () => new Response('<html>', { status: 200 })) as typeof fetch;
  await assert.rejects(createApiClient({ baseUrl: 'http://api.test', fetch: html }).getHealth(), SyntaxError);
});

test('ApiError carries the HTTP status and a readable message', () => {
  const error = new ApiError(404, 'GET /x failed with 404');
  assert.equal(error.name, 'ApiError');
  assert.equal(error.status, 404);
  assert.ok(error instanceof Error);
});
