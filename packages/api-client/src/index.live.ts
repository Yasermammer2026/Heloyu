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

test('the client completes register -> verify -> me -> languages, waitlist and campus -> sign out against the running API', async () => {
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

  const found = await client.searchLanguages({ q: 'مصري', locale: 'ar' });
  assert.equal(found.items[0]?.code, 'arz');
  assert.equal(found.items[0]?.parent_code, 'ar');
  const joined = await client.joinWaitlist('arz', 'partner', { level: 'a2', contact_consent: true });
  assert.equal(joined.language.name, 'العربية المصرية');
  assert.deepEqual(
    (await client.waitlists()).map((entry) => entry.language.code),
    ['arz'],
  );
  await client.leaveWaitlist('arz', 'partner');
  assert.deepEqual(await client.waitlists(), []);

  // Campus Connect against the fictional university the test reset seeds (kestrel.example, invite "kestrel-week").
  const invite = await client.invite('kestrel-week');
  assert.deepEqual([invite.valid, invite.university.short_name], [true, 'Kestrel']);
  assert.equal((await client.attributeInvite('kestrel-week')).university.name, 'Kestrel University');
  const uniEmail = `live-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@mail.kestrel.example`;
  assert.equal((await client.matchUniversity(uniEmail)).city, 'Dublin');
  assert.equal((await client.sendCampusCode(uniEmail)).expires_in, 600);
  const campus = await client.verifyCampusCode(await latestCode(uniEmail));
  assert.equal(campus.membership?.status, 'active');
  assert.equal(campus.invite?.university.short_name, 'Kestrel');
  await client.leaveCampus();
  assert.equal((await client.campus()).membership, null);

  const visible = await client.setVisibility('age', 'matches');
  assert.equal(visible.lines.find((line) => line.field === 'age')?.visibility, 'matches');
  const preview = await client.previewProfile('match');
  assert.ok(preview.lines.every((line) => line.visibility !== 'hidden'));
  const settings = await client.updateSettings({ larger_text: true });
  assert.equal(settings.larger_text, true);
  assert.equal((await client.settings()).quiet_hours.start, '22:00');

  // A 1 x 1 PNG goes in, a cleaned WebP comes back, and removing it leaves no photo.
  const png = Uint8Array.from(
    atob('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='),
    (char) => char.charCodeAt(0),
  );
  const form = new FormData();
  form.append('photo', new Blob([png], { type: 'image/png' }), 'dot.png');
  assert.equal((await client.uploadPhoto(form)).width, 1);
  const webp = new Uint8Array(await client.photo());
  assert.equal(String.fromCharCode(...webp.slice(8, 12)), 'WEBP');
  assert.equal((await client.myProfile()).photo?.height, 1);
  await client.deletePhoto();
  assert.equal((await client.myProfile()).photo, null);

  // Privacy: consent history, a data export downloaded once through its one-time link, and support.
  assert.ok((await client.consents()).some((consent) => consent.kind === 'terms' && !consent.optional));
  await client.requestExport();
  let exported = await client.exportStatus();
  for (let tries = 0; exported.status === 'pending' && tries < 50; tries += 1) {
    await new Promise((resolve) => setTimeout(resolve, 100));
    exported = await client.exportStatus();
  }
  assert.equal(exported.status, 'ready');
  const link = await client.exportLink();
  const download = await fetch(`${baseUrl.replace(/\/+$/, '')}${link.path}`);
  assert.equal(download.headers.get('content-type'), 'application/zip');
  assert.equal((await fetch(`${baseUrl.replace(/\/+$/, '')}${link.path}`)).status, 404); // once only
  assert.equal((await client.askSupport({ topic: 'privacy', message: 'سؤال' })).status, 'open');

  await client.signOut();
  await assert.rejects(client.me(), /This session has ended/);
});
