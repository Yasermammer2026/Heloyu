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

test('campus calls use their paths, bodies and the bearer token', async () => {
  const university = {
    id: 'u',
    name: 'Kestrel University',
    short_name: 'Kestrel',
    city: null,
    country: 'IE',
  };
  const membership = {
    university,
    status: 'active',
    verified_at: '2026-12-20T10:00:00Z',
    expires_at: '2027-12-20T10:00:00Z',
  };
  const { calls, fetchSpy } = recorder(
    json(200, university),
    json(200, { university, valid: true }),
    json(200, { university, attributed_at: '2026-12-20T10:00:00Z' }),
    json(202, { university, expires_in: 600 }),
    json(200, { membership, invite: null }),
    new Response(null, { status: 204 }),
  );
  const client = createApiClient({
    baseUrl: 'http://api.test',
    fetch: fetchSpy,
    tokens: { accessToken: async () => 'token', refresh: async () => null },
  });
  assert.equal((await client.matchUniversity('a+b@kestrel.example')).short_name, 'Kestrel');
  assert.equal((await client.invite('kestrel week')).valid, true);
  await client.attributeInvite('kestrel-week');
  await client.sendCampusCode('a@kestrel.example');
  assert.equal((await client.verifyCampusCode('123456')).membership?.status, 'active');
  await client.leaveCampus();
  assert.equal(calls[0]?.url, 'http://api.test/v1/universities/match?email=a%2Bb%40kestrel.example');
  assert.equal(calls[1]?.url, 'http://api.test/v1/invites/kestrel%20week');
  assert.deepEqual(
    calls
      .slice(2)
      .map((call) => [call.init?.method, call.url.replace('http://api.test', ''), call.init?.body ?? null]),
    [
      ['PUT', '/v1/me/invite', JSON.stringify({ slug: 'kestrel-week' })],
      ['POST', '/v1/me/campus/code', JSON.stringify({ email: 'a@kestrel.example' })],
      ['POST', '/v1/me/campus/verify', JSON.stringify({ code: '123456' })],
      ['DELETE', '/v1/me/campus', null],
    ],
  );
  assert.ok(
    calls
      .slice(2)
      .every((call) => (call.init?.headers as Record<string, string>).Authorization === 'Bearer token'),
  );
});

test('profile and settings calls use their paths, bodies and the bearer token', async () => {
  const lines = [{ field: 'age', value: '29', visibility: 'hidden' }];
  const profile = {
    display_name: 'Lina',
    active_language: null,
    photo: null,
    photo_visibility: 'hidden',
    lines,
  };
  const settings = {
    matching_paused: true,
    spark: false,
    quiet_hours: { enabled: true, start: '22:00', end: '08:00' },
    larger_text: false,
    share_local_time: false,
    notifications: {
      partner_messages: true,
      circle_replies: true,
      gathering_reminders: true,
      reading_nudges: false,
      new_introductions: true,
    },
    frequency: null,
    scope: 'world',
    home_country: null,
  };
  const { calls, fetchSpy } = recorder(
    json(200, profile),
    json(200, profile),
    json(200, { viewer: 'close', display_name: 'Lina', photo_shown: false, lines: [] }),
    json(200, settings),
    json(200, settings),
    json(200, { width: 540, height: 1080, updated_at: '2026-12-20T10:00:00Z' }),
    new Response(new Uint8Array([82, 73, 70, 70]), {
      status: 200,
      headers: { 'Content-Type': 'image/webp' },
    }),
    new Response(null, { status: 204 }),
  );
  const client = createApiClient({
    baseUrl: 'http://api.test',
    fetch: fetchSpy,
    tokens: { accessToken: async () => 'token', refresh: async () => null },
  });
  assert.equal((await client.myProfile()).lines[0]?.visibility, 'hidden');
  await client.setVisibility('age', 'close');
  assert.deepEqual((await client.previewProfile('close')).lines, []);
  assert.equal((await client.settings()).matching_paused, true);
  await client.updateSettings({ matching_paused: true });
  const form = new FormData();
  form.append('photo', new Blob([new Uint8Array([1, 2, 3])], { type: 'image/jpeg' }), 'me.jpg');
  assert.equal((await client.uploadPhoto(form)).width, 540);
  assert.deepEqual([...new Uint8Array(await client.photo())], [82, 73, 70, 70]);
  await client.deletePhoto();
  const upload = calls[5]?.init;
  assert.equal(upload?.body, form); // sent as multipart, not JSON
  assert.equal((upload?.headers as Record<string, string>)['Content-Type'], undefined);
  assert.deepEqual(
    calls.map((call) => [
      call.init?.method,
      call.url.replace('http://api.test', ''),
      call.init?.body ?? null,
    ]),
    [
      ['GET', '/v1/me/profile', null],
      ['PUT', '/v1/me/visibility/age', JSON.stringify({ visibility: 'close' })],
      ['GET', '/v1/me/profile/preview?as=close', null],
      ['GET', '/v1/me/settings', null],
      ['PATCH', '/v1/me/settings', JSON.stringify({ matching_paused: true })],
      ['PUT', '/v1/me/photo', form],
      ['GET', '/v1/me/photo', null],
      ['DELETE', '/v1/me/photo', null],
    ],
  );
  assert.ok(
    calls.every((call) => (call.init?.headers as Record<string, string>).Authorization === 'Bearer token'),
  );
});

test('questions: read, save with a revision, and remove with the revision in the query', async () => {
  const answer = { question: 'about_you', state: 'answered', text: 'Quiet', choices: [], revision: 2 };
  const questions = {
    version: 1,
    questions: [{ code: 'about_you', kind: 'text', choices: [], max_choices: 1, max_chars: 280 }],
    answers: [answer],
    ready_for_matching: false,
  };
  const { calls, fetchSpy } = recorder(
    json(200, questions),
    json(200, answer),
    new Response(null, { status: 204 }),
    json(409, { error: { code: 'answer_changed', message: 'Changed.', request_id: 'r1' } }),
  );
  const client = createApiClient({
    baseUrl: 'http://api.test',
    fetch: fetchSpy,
    tokens: { accessToken: async () => 'token', refresh: async () => null },
  });
  assert.equal((await client.questions()).answers[0]?.revision, 2);
  assert.equal(
    (await client.saveAnswer('about_you', { state: 'answered', text: 'Quiet', revision: 1 })).revision,
    2,
  );
  assert.equal(await client.removeAnswer('about_you', 2), undefined);
  await assert.rejects(
    client.saveAnswer('talk_style', { state: 'not_sure', revision: 0 }),
    (error: unknown) => {
      assert.ok(error instanceof ApiError);
      assert.equal(error.status, 409);
      assert.equal(error.code, 'answer_changed');
      return true;
    },
  );
  assert.deepEqual(
    calls.map((call) => [
      call.init?.method,
      call.url.replace('http://api.test', ''),
      call.init?.body ?? null,
    ]),
    [
      ['GET', '/v1/me/questions', null],
      [
        'PUT',
        '/v1/me/questions/about_you',
        JSON.stringify({ state: 'answered', text: 'Quiet', revision: 1 }),
      ],
      ['DELETE', '/v1/me/questions/about_you?revision=2', null],
      ['PUT', '/v1/me/questions/talk_style', JSON.stringify({ state: 'not_sure', revision: 0 })],
    ],
  );
  assert.ok(
    calls.every((call) => (call.init?.headers as Record<string, string>).Authorization === 'Bearer token'),
  );
});

test('AI profile help: read, opt in and out, remove and restore a suggestion', async () => {
  const empty = { topics: [], communication: [], motivations: [], partner_preferences: [] };
  const profile = {
    consent: true,
    available: true,
    state: 'ready',
    suggestions: { ...empty, topics: ['food'] },
    removed: { ...empty, topics: ['films'] },
  };
  const { calls, fetchSpy } = recorder(
    json(200, profile),
    json(200, { ...profile, consent: false, state: 'off', suggestions: empty }),
    new Response(null, { status: 204 }),
    new Response(null, { status: 204 }),
  );
  const client = createApiClient({
    baseUrl: 'http://api.test',
    fetch: fetchSpy,
    tokens: { accessToken: async () => 'token', refresh: async () => null },
  });
  assert.equal((await client.aiProfile()).suggestions.topics[0], 'food');
  assert.equal((await client.setAiProfileConsent(false)).state, 'off');
  assert.equal(await client.removeSuggestion('topics', 'films'), undefined);
  assert.equal(await client.restoreSuggestion('partner_preferences', 'corrects_gently'), undefined);
  assert.deepEqual(
    calls.map((call) => [
      call.init?.method,
      call.url.replace('http://api.test', ''),
      call.init?.body ?? null,
    ]),
    [
      ['GET', '/v1/me/ai-profile', null],
      [
        'PUT',
        '/v1/me/ai-profile/notice',
        JSON.stringify({ enabled: false, version: 'introductions-2', delete_answers: false }),
      ],
      ['DELETE', '/v1/me/ai-profile/suggestions/topics/films', null],
      ['PUT', '/v1/me/ai-profile/suggestions/partner_preferences/corrects_gently', null],
    ],
  );
});

test('introductions: read and change matching, answer, fetch a photo and end a partnership', async () => {
  const idle = {
    format: 'partner',
    chosen: true,
    state: 'waiting',
    paused_reason: null,
    waiting_since: '2026-12-22T10:00:00Z',
    nobody_fits: false,
    suggestions: [],
    introduction: {
      id: 'i-1',
      format: 'partner',
      expires_at: '2026-12-24T10:00:00Z',
      my_response: 'pending',
    },
    room: null,
  };
  const matching = {
    circle_limit: 2,
    partner_limit: 1,
    partner_cap: 3,
    available: true,
    ready: true,
    formats: [idle],
  };
  const introduction = {
    id: 'i-1',
    format: 'partner',
    state: 'offered',
    my_response: 'accepted',
    created_at: '2026-12-22T10:00:00Z',
    expires_at: '2026-12-24T10:00:00Z',
    facts: [{ kind: 'interest', value: 'food' }],
    people: [
      { user_id: 'u-2', display_name: 'Omar', hello: 'Hi', photo_shown: true, lines: [], test: false },
    ],
    room_id: null,
    said_yes: null,
    size: 2,
    seat: false,
    circle_members: null,
  };
  const { calls, fetchSpy } = recorder(
    json(200, matching),
    json(200, matching),
    json(200, introduction),
    json(200, introduction),
    json(200, { ...introduction, state: 'declined', my_response: 'declined', people: [] }),
    json(200, { ...introduction, my_response: 'pending' }),
    new Response(new Uint8Array([1, 2, 3]), { status: 200 }),
    new Response(null, { status: 204 }),
    json(200, { text: null }),
    json(200, { text: 'Hi' }),
  );
  const client = createApiClient({
    baseUrl: 'http://api.test',
    fetch: fetchSpy,
    tokens: { accessToken: async () => 'token', refresh: async () => null },
  });
  assert.equal((await client.matching()).formats[0]?.introduction?.id, 'i-1');
  assert.equal((await client.changeMatching('partner', 'pause')).ready, true);
  assert.equal((await client.introduction('i-1')).facts[0]?.value, 'food');
  assert.equal((await client.acceptIntroduction('i-1')).my_response, 'accepted');
  assert.equal((await client.declineIntroduction('i-1')).people.length, 0);
  assert.equal((await client.withdrawIntroduction('i-1')).my_response, 'pending');
  assert.equal((await client.introductionPhoto('i-1', 'u-2')).byteLength, 3);
  assert.equal(await client.endPartnership(), undefined);
  assert.equal((await client.hello()).text, null);
  assert.equal((await client.saveHello('Hi')).text, 'Hi');
  assert.deepEqual(
    calls.map((call) => [call.init?.method, call.url.replace('http://api.test', '')]),
    [
      ['GET', '/v1/me/matching'],
      ['POST', '/v1/me/matching/partner/pause'],
      ['GET', '/v1/introductions/i-1'],
      ['POST', '/v1/introductions/i-1/accept'],
      ['POST', '/v1/introductions/i-1/decline'],
      ['POST', '/v1/introductions/i-1/withdraw'],
      ['GET', '/v1/introductions/i-1/people/u-2/photo'],
      ['POST', '/v1/me/partnership/end'],
      ['GET', '/v1/me/hello'],
      ['PUT', '/v1/me/hello'],
    ],
  );
  assert.ok(
    calls.every((call) => (call.init?.headers as Record<string, string>).Authorization === 'Bearer token'),
  );
});

test('safety and privacy calls use their paths, bodies and the bearer token', async () => {
  const none = () => new Response(null, { status: 204 });
  const restriction = { restriction: null };
  const exportOut = { status: 'ready', requested_at: 't', ready_at: 't', expires_at: 't' };
  const deletion = { scheduled_for: '2027-01-03T10:00:00Z', requested_at: '2026-12-20T10:00:00Z' };
  const consent = {
    kind: 'ai_assist',
    version: null,
    source: 'settings',
    granted_at: 't',
    revoked_at: 't',
    optional: true,
  };
  const { calls, fetchSpy } = recorder(
    none(),
    none(),
    json(200, [{ user_id: 'p1', display_name: 'Maya', blocked_at: 't' }]),
    json(201, { id: 'r1', category: 'spam', created_at: 't', status: 'received' }),
    json(200, []),
    json(200, restriction),
    json(201, restriction),
    json(201, { id: 's1', topic: 'safety', status: 'open', created_at: 't' }),
    json(200, []),
    json(201, [{ user_id: 'p1', display_name: 'Maya' }]),
    json(200, [consent]),
    json(200, [consent]),
    json(202, { ...exportOut, status: 'pending' }),
    json(200, exportOut),
    json(200, { path: '/v1/exports/abc', expires_at: 't' }),
    json(200, deletion),
    json(202, deletion),
    none(),
  );
  const client = createApiClient({
    baseUrl: 'http://api.test',
    fetch: fetchSpy,
    tokens: { accessToken: async () => 'token', refresh: async () => null },
  });
  await client.block('p1');
  await client.unblock('p1');
  assert.equal((await client.blocks())[0]?.display_name, 'Maya');
  assert.equal(
    (await client.report({ user_id: 'p1', category: 'spam', also_block: true })).status,
    'received',
  );
  await client.reports();
  assert.equal((await client.restriction()).restriction, null);
  await client.appeal('It was a misunderstanding.');
  await client.askSupport({ topic: 'safety', message: 'Help' });
  await client.supportRequests();
  assert.equal((await client.fictionalPeople())[0]?.display_name, 'Maya');
  await client.consents();
  assert.equal((await client.revokeConsent('ai_assist'))[0]?.optional, true);
  assert.equal((await client.requestExport()).status, 'pending');
  assert.equal((await client.exportStatus()).status, 'ready');
  assert.equal((await client.exportLink()).path, '/v1/exports/abc');
  await client.deletion();
  assert.equal((await client.requestDeletion()).scheduled_for, deletion.scheduled_for);
  await client.cancelDeletion();
  assert.deepEqual(
    calls.map((call) => [
      call.init?.method,
      call.url.replace('http://api.test', ''),
      call.init?.body ?? null,
    ]),
    [
      ['POST', '/v1/blocks', JSON.stringify({ user_id: 'p1' })],
      ['DELETE', '/v1/blocks/p1', null],
      ['GET', '/v1/me/blocks', null],
      ['POST', '/v1/reports', JSON.stringify({ user_id: 'p1', category: 'spam', also_block: true })],
      ['GET', '/v1/me/reports', null],
      ['GET', '/v1/me/restriction', null],
      ['POST', '/v1/me/appeal', JSON.stringify({ message: 'It was a misunderstanding.' })],
      ['POST', '/v1/support', JSON.stringify({ topic: 'safety', message: 'Help' })],
      ['GET', '/v1/me/support', null],
      ['POST', '/v1/dev/fictional-people', null],
      ['GET', '/v1/me/consents', null],
      ['POST', '/v1/me/consents/ai_assist/revoke', null],
      ['POST', '/v1/me/export', null],
      ['GET', '/v1/me/export', null],
      ['POST', '/v1/me/export/link', null],
      ['GET', '/v1/me/deletion', null],
      ['POST', '/v1/me/deletion', JSON.stringify({ confirm: true })],
      ['DELETE', '/v1/me/deletion', null],
    ],
  );
  assert.ok(
    calls.every((call) => (call.init?.headers as Record<string, string>).Authorization === 'Bearer token'),
  );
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

const spanish = {
  code: 'es',
  name: 'Spanish',
  native_name: 'Español',
  script: 'Latn',
  direction: 'ltr',
  parent_code: null,
  matching_status: 'waitlist',
  ui_localized: false,
  ai_supported: false,
  level_scale: 'cefr',
};
const waitlist = {
  language: spanish,
  offered_language: null,
  format: 'partner',
  level: 'b1',
  scope: 'world',
  joined_at: '2026-12-19T10:00:00Z',
};

test('language search sends its query with defaults and parses pages', async () => {
  const { calls, fetchSpy } = recorder(
    json(200, { items: [spanish], next_offset: 50 }),
    json(200, { items: [], next_offset: null }),
    json(200, {
      ...spanish,
      code: 'ar',
      direction: 'rtl',
      dialects: [{ ...spanish, code: 'arz', parent_code: 'ar' }],
    }),
  );
  const client = createApiClient({ baseUrl: 'http://api.test', fetch: fetchSpy });
  const page = await client.searchLanguages({ q: 'españ ol' });
  assert.deepEqual([page.items[0]?.native_name, page.next_offset], ['Español', 50]);
  await client.searchLanguages({ q: 'عربي', locale: 'ar', limit: 10, offset: 20 });
  const arabic = await client.language('a/r', 'ar');
  assert.equal(arabic.dialects[0]?.parent_code, 'ar');
  const urls = calls.map((call) => new URL(call.url));
  assert.equal(urls[0]?.search, '?q=espa%C3%B1+ol&locale=en&limit=50&offset=0');
  assert.deepEqual(Object.fromEntries(urls[1]?.searchParams ?? []), {
    q: 'عربي',
    locale: 'ar',
    limit: '10',
    offset: '20',
  });
  assert.equal(urls[2]?.pathname, '/v1/languages/a%2Fr');
  assert.equal(calls[0]?.init?.headers && 'Authorization' in calls[0].init.headers, false);
});

test('waitlists are authenticated and use PUT and DELETE on the list itself', async () => {
  const { calls, fetchSpy } = recorder(
    json(201, waitlist),
    json(200, [waitlist]),
    new Response(null, { status: 204 }),
  );
  const client = createApiClient({ baseUrl: 'http://api.test', fetch: fetchSpy, tokens: tokens('at', null) });
  const joined = await client.joinWaitlist('es', 'partner', {
    level: 'b1',
    offered_language: 'ar',
    contact_consent: true,
  });
  assert.equal(joined.language.code, 'es');
  assert.equal((await client.waitlists())[0]?.level, 'b1');
  assert.equal(await client.leaveWaitlist('es', 'circle'), undefined);
  assert.deepEqual(
    calls.map((call) => `${call.init?.method} ${new URL(call.url).pathname}`),
    ['PUT /v1/me/waitlists/es/partner', 'GET /v1/me/waitlists', 'DELETE /v1/me/waitlists/es/circle'],
  );
  assert.equal(
    calls[0]?.init?.body,
    JSON.stringify({ level: 'b1', offered_language: 'ar', contact_consent: true }),
  );
  assert.ok(
    calls.every((call) => (call.init?.headers as Record<string, string>).Authorization === 'Bearer at'),
  );
});

test('a waitlist entry with an unknown level is rejected as a bad response', async () => {
  const client = createApiClient({
    baseUrl: 'http://api.test',
    fetch: respond(200, [{ ...waitlist, level: 'fluent' }]),
    tokens: tokens('at', null),
  });
  await assert.rejects(client.waitlists(), (error: ApiError) => error.code === 'bad_response');
});

const onboardingState = {
  step: 'you',
  languages: { targets: [{ language: spanish, level: 'b1', active: true }], spoken: [] },
  profile: {
    display_name: null,
    home_region: null,
    home_country: null,
    days: null,
    three_words: null,
    gender: null,
  },
  preferences: null,
  spark: false,
};

test('onboarding calls are authenticated, use the right verbs and parse the shared state', async () => {
  const { calls, fetchSpy } = recorder(
    json(200, onboardingState),
    json(200, onboardingState),
    json(200, { ...onboardingState, step: 'rhythm' }),
    json(200, { ...onboardingState, step: 'promise' }),
    json(200, { ...onboardingState, step: 'questions' }),
    json(200, { ...account, status: 'active' }),
    json(200, [{ code: 'food', name: 'الطعام' }]),
    json(200, [{ code: 'IE', name: 'أيرلندا' }]),
  );
  const client = createApiClient({ baseUrl: 'http://api.test', fetch: fetchSpy, tokens: tokens('at', null) });
  assert.equal((await client.onboarding()).step, 'you');
  await client.putLanguages({
    targets: [{ code: 'es', level: 'b1' }],
    active: 'es',
    spoken: ['ar'],
    spoken_levels: { ar: 'native' },
  });
  assert.equal((await client.putProfile({ display_name: 'Lina', home_country: 'IE' })).step, 'rhythm');
  const rhythm = await client.putPreferences({
    gender: 'prefer_not',
    interests: ['food'],
    modes: ['text'],
    formats: ['partner'],
    timezone: 'Europe/Dublin',
  });
  assert.equal(rhythm.step, 'promise');
  const agreed = await client.agreeOnboarding({
    community_rules_version: 'v1',
    notice_version: 'introductions-2',
  });
  assert.equal(agreed.step, 'questions');
  const done = await client.completeOnboarding();
  assert.equal(done.status, 'active');
  assert.equal((await client.interests('ar'))[0]?.name, 'الطعام');
  assert.equal((await client.countries('ar'))[0]?.code, 'IE');
  assert.deepEqual(
    calls.map((call) => `${call.init?.method} ${new URL(call.url).pathname}${new URL(call.url).search}`),
    [
      'GET /v1/me/onboarding',
      'PUT /v1/me/languages',
      'PUT /v1/me/profile',
      'PUT /v1/me/preferences',
      'POST /v1/me/onboarding/agree',
      'POST /v1/me/onboarding/complete',
      'GET /v1/interests?locale=ar',
      'GET /v1/countries?locale=ar',
    ],
  );
  const authed = calls
    .slice(0, 6)
    .map((call) => (call.init?.headers as Record<string, string>).Authorization);
  assert.deepEqual(authed, Array(6).fill('Bearer at'));
});

test('rooms: list, read in a locale, mute, grant Close, fetch a photo and leave', async () => {
  const person = {
    user_id: 'u-2',
    display_name: 'عمر',
    hello: 'مرحبا',
    photo_shown: false,
    lines: [],
    test: true,
  };
  const language = {
    code: 'ar',
    name: 'Arabic',
    native_name: 'العربية',
    script: 'Arab',
    direction: 'rtl',
    parent_code: null,
    matching_status: 'open',
    ui_localized: true,
    ai_supported: true,
    level_scale: 'cefr',
  };
  const context = {
    room_id: 'r 1',
    kind: 'partner',
    language_code: 'ar',
    members: [{ user_id: 'u-2', learning: { code: 'en', level: 'b1' } }],
    shared_interests: ['food'],
    facts: [{ kind: 'interest', value: 'food' }],
  };
  const room = {
    id: 'r 1',
    kind: 'partner',
    language,
    member_count: 2,
    capacity: 2,
    members: [{ me: false, person, learning: { code: 'en', level: 'b1' }, close: false, time_zone: null }],
    opening_question: { id: 'food-home', text: 'ما الطبق الذي يذكّرك بطعم البيت؟' },
    muted: false,
    created_at: '2026-12-23T10:00:00Z',
    joined_at: '2026-12-23T10:00:00Z',
    context,
  };
  const { calls, fetchSpy } = recorder(
    json(200, [
      {
        id: 'r 1',
        kind: 'partner',
        member_count: 2,
        others: [person],
        muted: false,
        created_at: room.created_at,
        context,
      },
    ]),
    json(200, room),
    new Response(null, { status: 204 }),
    new Response(null, { status: 204 }),
    new Response(new Uint8Array([9, 9]), { status: 200 }),
    new Response(null, { status: 204 }),
    json(201, { id: 'rep-1', category: 'spam', created_at: room.created_at, status: 'received' }),
  );
  const client = createApiClient({
    baseUrl: 'http://api.test',
    fetch: fetchSpy,
    tokens: { accessToken: async () => 'token', refresh: async () => null },
  });
  assert.equal((await client.rooms())[0]?.others[0]?.hello, 'مرحبا');
  assert.equal((await client.room('r 1', 'ar')).opening_question.id, 'food-home');
  assert.equal(await client.muteRoom('r 1', true), undefined);
  assert.equal(await client.setClose('r 1', 'u-2', true), undefined);
  assert.equal((await client.roomPhoto('r 1', 'u-2')).byteLength, 2);
  assert.equal(await client.leaveRoom('r 1'), undefined);
  assert.equal(
    (await client.report({ user_id: 'u-2', category: 'spam', context: 'hello', room_id: 'r 1' })).status,
    'received',
  );
  assert.deepEqual(
    calls.map((call) => [
      call.init?.method,
      call.url.replace('http://api.test', ''),
      call.init?.body ?? null,
    ]),
    [
      ['GET', '/v1/rooms', null],
      ['GET', '/v1/rooms/r%201?locale=ar', null],
      ['PUT', '/v1/rooms/r%201/mute', JSON.stringify({ muted: true })],
      ['PUT', '/v1/rooms/r%201/people/u-2/close', JSON.stringify({ close: true })],
      ['GET', '/v1/rooms/r%201/people/u-2/photo', null],
      ['POST', '/v1/rooms/r%201/leave', null],
      [
        'POST',
        '/v1/reports',
        JSON.stringify({ user_id: 'u-2', category: 'spam', context: 'hello', room_id: 'r 1' }),
      ],
    ],
  );
});

test('a partner break: set it, end one named partnership, and read the break fields (CIR-10)', async () => {
  const none = () => new Response(null, { status: 204 });
  const summary = { id: 'r 1', kind: 'partner', joined_at: 't', on_break: true, partner_on_break: false };
  const matching = {
    circle_limit: 2,
    partner_limit: 1,
    partner_cap: 3,
    available: true,
    ready: true,
    formats: [
      {
        format: 'partner',
        chosen: true,
        state: 'waiting',
        paused_reason: null,
        waiting_since: 't',
        nobody_fits: false,
        suggestions: [],
        introduction: null,
        room: summary,
        rooms: [summary, { id: 'r 2', kind: 'partner', joined_at: 't' }],
        room_for_another: true,
        at_cap: false,
      },
      // An older server: none of the new fields. They read as "no break" and "may ask".
      {
        format: 'circle',
        chosen: true,
        state: 'idle',
        paused_reason: null,
        waiting_since: null,
        nobody_fits: false,
        suggestions: [],
        introduction: null,
        room: null,
      },
    ],
  };
  const { calls, fetchSpy } = recorder(none(), none(), none(), json(200, matching));
  const client = createApiClient({
    baseUrl: 'http://api.test',
    fetch: fetchSpy,
    tokens: { accessToken: async () => 'token', refresh: async () => null },
  });
  assert.equal(await client.setBreak('r 1', true), undefined);
  assert.equal(await client.endPartnership('r 2'), undefined);
  assert.equal(await client.endPartnership(), undefined);
  const [partner, circle] = (await client.matching()).formats;
  assert.deepEqual(
    partner?.rooms.map((room) => [room.id, room.on_break, room.partner_on_break]),
    [
      ['r 1', true, false],
      ['r 2', false, false],
    ],
  );
  assert.deepEqual([circle?.rooms, circle?.room_for_another, circle?.at_cap], [[], true, false]);
  assert.deepEqual(
    calls.map((call) => [
      call.init?.method,
      call.url.replace('http://api.test', ''),
      call.init?.body ?? null,
    ]),
    [
      ['PUT', '/v1/rooms/r%201/break', JSON.stringify({ on_break: true })],
      ['POST', '/v1/me/partnership/end', JSON.stringify({ room_id: 'r 2' })],
      ['POST', '/v1/me/partnership/end', null],
      ['GET', '/v1/me/matching', null],
    ],
  );
});
