import assert from 'node:assert/strict';
import { test } from 'node:test';

import { createAdminClient } from './admin.ts';
import { ApiError } from './index.ts';

interface Seen {
  url: string;
  method: string;
  headers: Record<string, string>;
  body: unknown;
}

function fake(status: number, payload: unknown, seen: Seen[] = []) {
  const impl = async (url: string | URL | Request, init?: RequestInit) => {
    seen.push({
      url: String(url),
      method: String(init?.method),
      headers: init?.headers as Record<string, string>,
      body: init?.body ? JSON.parse(String(init.body)) : undefined,
    });
    return new Response(status === 204 ? null : JSON.stringify(payload), { status });
  };
  return impl as typeof fetch;
}

const TOKENS = { access_token: 'a', refresh_token: 'r', token_type: 'bearer', expires_in: 900 };
const STAFF = {
  id: 's1',
  email: 'mod@heloyu-staff.example',
  display_name: 'Mod',
  role: 'moderator',
  active: true,
  created_at: '2026-12-20T09:00:00Z',
};

test('sign-in sends no token and returns the TOTP step', async () => {
  const seen: Seen[] = [];
  const client = createAdminClient({
    baseUrl: 'http://api/',
    fetch: fake(200, { ...TOKENS, mfa: 'enrol', factor_id: null }, seen),
  });
  const result = await client.signIn({ email: 'a@b.c', password: 'pw' });
  assert.equal(result.mfa, 'enrol');
  assert.equal(seen[0]?.url, 'http://api/admin/v1/auth/sign-in');
  assert.equal(seen[0]?.headers.Authorization, undefined);
  assert.deepEqual(seen[0]?.body, { email: 'a@b.c', password: 'pw' });
});

test('authenticated calls carry the bearer token; ids and queries are encoded', async () => {
  const seen: Seen[] = [];
  const client = createAdminClient({ baseUrl: 'http://api', accessToken: 'tok', fetch: fake(200, [], seen) });
  await client.cases('in_review');
  await client.audit({ action: 'staff.', before: undefined });
  await client.support();
  assert.equal(seen[0]?.url, 'http://api/admin/v1/cases?status=in_review');
  assert.equal(seen[0]?.headers.Authorization, 'Bearer tok');
  assert.equal(seen[1]?.url, 'http://api/admin/v1/audit?action=staff.');
  assert.equal(seen[2]?.url, 'http://api/admin/v1/support');
  const one = createAdminClient({ baseUrl: 'http://api', accessToken: 'tok', fetch: fake(200, STAFF, seen) });
  await one.updateStaff('a/b', { role: 'support' });
  assert.equal(seen[3]?.url, 'http://api/admin/v1/staff/a%2Fb');
  assert.equal(seen[3]?.method, 'PATCH');
  assert.deepEqual(seen[3]?.body, { role: 'support' });
});

test('204 answers resolve to undefined', async () => {
  const client = createAdminClient({ baseUrl: 'http://api', accessToken: 't', fetch: fake(204, null) });
  assert.equal(await client.signOut(), undefined);
  assert.equal(await client.resetMfa('x'), undefined);
  assert.equal(await client.decideAppeal('x', { outcome: 'upheld' }), undefined);
  assert.equal(
    await client.setPassword({ email: 'a@b.c', code: '123456', password: 'long password' }),
    undefined,
  );
});

test('API errors keep their code, message and fields', async () => {
  const client = createAdminClient({
    baseUrl: 'http://api',
    accessToken: 't',
    fetch: fake(409, {
      error: { code: 'same_reviewer', message: 'Someone else decides.', fields: {}, request_id: 'r1' },
    }),
  });
  await assert.rejects(client.decideAppeal('x', { outcome: 'overturned' }), (error: unknown) => {
    assert.ok(error instanceof ApiError);
    assert.equal(error.status, 409);
    assert.equal(error.code, 'same_reviewer');
    assert.equal(error.requestId, 'r1');
    return true;
  });
});

test('non-JSON errors, bad payloads, network failures and timeouts are ApiErrors', async () => {
  const html = (async () => new Response('<html>', { status: 502 })) as unknown as typeof fetch;
  await assert.rejects(createAdminClient({ baseUrl: 'http://api', fetch: html }).stats(), /failed/);
  const wrong = createAdminClient({ baseUrl: 'http://api', fetch: fake(200, { nope: true }) });
  await assert.rejects(
    wrong.me(),
    (error: unknown) => error instanceof ApiError && error.code === 'bad_response',
  );
  const down = (async () => {
    throw new TypeError('fetch failed');
  }) as unknown as typeof fetch;
  await assert.rejects(
    createAdminClient({ baseUrl: 'http://api', fetch: down }).me(),
    (error: unknown) => error instanceof ApiError && error.code === 'network_error',
  );
  const slow = (async () => {
    throw Object.assign(new Error('slow'), { name: 'TimeoutError' });
  }) as unknown as typeof fetch;
  await assert.rejects(
    createAdminClient({ baseUrl: 'http://api', fetch: slow }).me(),
    (error: unknown) => error instanceof ApiError && error.code === 'timeout',
  );
});

test('every method reaches its documented path', async () => {
  const seen: Seen[] = [];
  const any = fake(200, {}, seen);
  const client = createAdminClient({ baseUrl: 'http://api', accessToken: 't', fetch: any });
  const calls: Array<() => Promise<unknown>> = [
    () => client.enrol(),
    () => client.verify({ factor_id: 'f', code: '123456' }),
    () => client.refresh('r'),
    () => client.forgotPassword({ email: 'a@b.c', language: 'ar' }),
    () => client.findAccount({ email: 'a@b.c' }),
    () => client.caseDetail('c1'),
    () => client.moveCase('c1', { to: 'closed', resolution: 'done' }),
    () => client.restrict('u1', { reason: 'spam', days: 7 }),
    () => client.lift('r1'),
    () => client.appeals(),
    () => client.updateSupport('s1', 'closed'),
    () => client.languages(),
    () => client.updateLanguage('nl', 'open'),
    () => client.universities(),
    () => client.addUniversity({ name: 'Heron', short_name: 'H', country: 'IE', domains: ['h.example'] }),
    () => client.updateUniversity('u1', 'paused'),
    () => client.addInvite('u1', { label: 'x' }),
    () => client.revokeInvite('i1'),
    () => client.staff(),
    () => client.createStaff({ email: 'a@b.c', display_name: 'A', role: 'support', language: 'en' }),
  ];
  for (const run of calls) await run().catch(() => undefined); // payload shapes vary; paths are what count
  assert.deepEqual(
    seen.map((call) => `${call.method} ${call.url.replace('http://api', '').split('?')[0]}`),
    [
      'POST /admin/v1/auth/mfa/enrol',
      'POST /admin/v1/auth/mfa/verify',
      'POST /admin/v1/auth/refresh',
      'POST /admin/v1/auth/password/forgot',
      'GET /admin/v1/accounts/lookup',
      'GET /admin/v1/cases/c1',
      'POST /admin/v1/cases/c1/move',
      'POST /admin/v1/accounts/u1/restriction',
      'POST /admin/v1/restrictions/r1/lift',
      'GET /admin/v1/appeals',
      'PATCH /admin/v1/support/s1',
      'GET /admin/v1/languages',
      'PATCH /admin/v1/languages/nl',
      'GET /admin/v1/universities',
      'POST /admin/v1/universities',
      'PATCH /admin/v1/universities/u1',
      'POST /admin/v1/universities/u1/invites',
      'POST /admin/v1/invites/i1/revoke',
      'GET /admin/v1/staff',
      'POST /admin/v1/staff',
    ],
  );
});

const OVERVIEW = {
  generated_at: '2026-12-23T09:00:00Z',
  matching_enabled: true,
  queue: [
    { format: 'partner', waiting: 12, paused: null, median_wait_hours: 3.5, p90_wait_hours: 20 },
    { format: 'circle', waiting: null, paused: 0, median_wait_hours: null, p90_wait_hours: null },
  ],
  introductions_7d: [{ key: 'partner.accepted', count: 6 }],
  partners_open: null,
  circles: { open: 0, full: 0, seats_filled: 0, seats_total: 0 },
  ai: {
    provider: 'fake',
    paused: false,
    calls_today: 3,
    daily_cap: 500,
    questions_today: 3,
    questions_cap: 2000,
    pages_today: 1,
    pages_cap: 1000,
    errors_today: 0,
    tokens_in_today: 120,
    tokens_out_today: 120,
    by_state: [],
  },
  switches: [
    { name: 'matching', paused: false, updated_at: null },
    { name: 'ai_profile', paused: true, updated_at: '2026-12-23T08:00:00Z' },
  ],
};

test('the matching overview keeps hidden small groups as null', async () => {
  const client = createAdminClient({ baseUrl: 'http://api', accessToken: 'tok', fetch: fake(200, OVERVIEW) });
  const overview = await client.matching();
  assert.equal(overview.queue[1]?.waiting, null);
  assert.equal(overview.partners_open, null);
  assert.equal(overview.switches[1]?.paused, true);
});

test('a switch is set with PUT on its name, with the reason; every switch comes back', async () => {
  const seen: Seen[] = [];
  const switched = [
    { name: 'matching', paused: false, updated_at: null },
    { name: 'ai_profile', paused: true, updated_at: '2026-12-23T09:00:00Z' },
  ];
  const client = createAdminClient({
    baseUrl: 'http://api',
    accessToken: 'tok',
    fetch: fake(200, switched, seen),
  });
  const result = await client.setSwitch('ai_profile', { paused: true, reason: 'Provider incident' });
  assert.equal(result.find((item) => item.name === 'ai_profile')?.paused, true);
  assert.equal(seen[0]?.method, 'PUT');
  assert.equal(seen[0]?.url, 'http://api/admin/v1/switches/ai_profile');
  assert.deepEqual(seen[0]?.body, { paused: true, reason: 'Provider incident' });
});

test('a forbidden switch change surfaces the API error code', async () => {
  const denied = { error: { code: 'missing_permission', message: 'No.', request_id: 'r1' } };
  const client = createAdminClient({ baseUrl: 'http://api', accessToken: 'tok', fetch: fake(403, denied) });
  await assert.rejects(client.setSwitch('matching', { paused: true }), (error: unknown) => {
    assert.ok(error instanceof ApiError);
    assert.equal(error.status, 403);
    assert.equal(error.code, 'missing_permission');
    return true;
  });
});
