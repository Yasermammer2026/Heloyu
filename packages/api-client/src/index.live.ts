/**
 * Live connectivity and contract check against a running API (the isolated test API in `make test-integration`).
 * Required when run: fails if HELOYU_API_URL is missing or the API is unreachable. Never skips.
 */
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { createApiClient } from './index.ts';

const baseUrl = process.env.HELOYU_API_URL;

test('the running API answers /health in the shape the client expects', async () => {
  assert.ok(baseUrl, 'HELOYU_API_URL must be set (make test-integration sets it to the test API)');
  const health = await createApiClient({ baseUrl, timeoutMs: 5000 }).getHealth();
  assert.equal(health.status, 'ok');
  assert.equal(health.service, 'heloyu-api');
});

test('the running API reports its database and Redis ready', async () => {
  assert.ok(baseUrl, 'HELOYU_API_URL must be set');
  const response = await fetch(`${baseUrl.replace(/\/+$/, '')}/health/ready`, {
    signal: AbortSignal.timeout(5000),
  });
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { status: 'ok', database: 'ok', redis: 'ok' });
});
