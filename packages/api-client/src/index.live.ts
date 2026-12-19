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

const mailpit = process.env.HELOYU_MAILPIT_URL;

async function latestCode(address: string): Promise<string> {
  assert.ok(mailpit, 'HELOYU_MAILPIT_URL must be set (the test Mailpit)');
  for (let attempt = 0; attempt < 50; attempt += 1) {
    const search = await fetch(`${mailpit}/api/v1/search?query=${encodeURIComponent(`to:"${address}"`)}`);
    const { messages } = (await search.json()) as { messages: { ID: string }[] };
    if (messages[0]) {
      const detail = (await (await fetch(`${mailpit}/api/v1/message/${messages[0].ID}`)).json()) as {
        Text: string;
      };
      const code = /\b(\d{6})\b/.exec(detail.Text)?.[1];
      if (code) return code;
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  return assert.fail(`no code e-mailed to ${address}`);
}

test('the client completes register -> verify -> me -> sign out against the running API', async () => {
  assert.ok(baseUrl, 'HELOYU_API_URL must be set');
  let access: string | null = null;
  const client = createApiClient({
    baseUrl,
    timeoutMs: 10_000,
    tokens: { accessToken: async () => access, refresh: async () => null },
  });
  const terms = await client.legal('terms', 'en');
  const privacy = await client.legal('privacy', 'ar');
  assert.equal(terms.is_draft, true);
  const email = `live-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`;
  const device = `device-${'x'.repeat(40)}`;
  const accepted = await client.register({
    email,
    password: 'a long live-test password',
    date_of_birth: '1990-05-17',
    terms_version: terms.version,
    privacy_version: privacy.version,
    accept_terms: true,
    language: 'ar',
    device_binding: device,
  });
  assert.equal(accepted.status, 'accepted');
  const session = await client.verify({ email, code: await latestCode(email), device_binding: device });
  assert.equal(session.account.status, 'onboarding');
  assert.equal(session.account.language, 'ar');
  access = session.access_token;
  assert.equal((await client.me()).id, session.account.id);
  await client.signOut();
  await assert.rejects(client.me(), /This session has ended/);
});
