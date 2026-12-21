import { execFileSync } from 'node:child_process';
import { createHmac, randomUUID } from 'node:crypto';
import path from 'node:path';

import { expect, type Page } from '@playwright/test';

/**
 * Staff helpers for the admin end-to-end tests. Staff are created with the real CLI and fictional reports with
 * a test-support script, both against the isolated TEST stack only (checked here and again in Python).
 */
const API_DIR = path.resolve(__dirname, '../../../../services/api');
export const STAFF_PASSWORD = 'a long staff password 7';

function testEnvironment(): NodeJS.ProcessEnv {
  const env = process.env;
  const database = env.DATABASE_URL ?? '';
  const mailpit = env.TEST_MAILPIT_URL ?? '';
  if (env.ENVIRONMENT !== 'test' || !/@127\.0\.0\.1:\d+\/\w+_test$/.test(database)) {
    throw new Error('staff e2e helpers need the isolated test stack (run through `make test-admin`)');
  }
  if (!mailpit.startsWith('http://127.0.0.1:'))
    throw new Error('TEST_MAILPIT_URL must be the local test Mailpit');
  return env;
}

function python(args: string[]): string {
  return execFileSync('uv', ['run', '--quiet', 'python', ...args], {
    cwd: API_DIR,
    env: testEnvironment(),
    encoding: 'utf8',
    timeout: 120_000,
  });
}

/** RFC 6238 TOTP (SHA-1, 6 digits, 30 s), as authenticator apps compute it. */
export function totp(secret: string, at = Date.now()): string {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
  let bits = '';
  for (const char of secret.replace(/=+$/, '').toUpperCase()) {
    bits += alphabet.indexOf(char).toString(2).padStart(5, '0');
  }
  const key = Buffer.from(bits.match(/.{8}/g)!.map((byte) => parseInt(byte, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(at / 1000 / 30)));
  const digest = createHmac('sha1', key).update(counter).digest();
  const offset = digest[digest.length - 1]! & 0x0f;
  const value = (digest.readUInt32BE(offset) & 0x7fffffff) % 1_000_000;
  return value.toString().padStart(6, '0');
}

/** The newest 6-digit code e-mailed to `address` in the test Mailpit, once `count` messages have arrived. */
export async function mailedCode(address: string, count = 1): Promise<string> {
  const base = testEnvironment().TEST_MAILPIT_URL!;
  const deadline = Date.now() + 15_000;
  for (;;) {
    const search = await fetch(`${base}/api/v1/search?query=${encodeURIComponent(`to:"${address}"`)}`);
    const { messages } = (await search.json()) as { messages: { ID: string }[] };
    if (messages.length >= count) {
      const detail = (await (await fetch(`${base}/api/v1/message/${messages[0]!.ID}`)).json()) as {
        Text: string;
      };
      const code = /\b(\d{6})\b/.exec(detail.Text)?.[1];
      if (code) return code;
    }
    if (Date.now() > deadline) throw new Error(`no code e-mailed to ${address}`);
    await new Promise((resolve) => setTimeout(resolve, 300));
  }
}

export type Role = 'support' | 'moderator' | 'operations' | 'administrator';

export const staffEmail = (role: string) => `staff-${role}-${randomUUID().slice(0, 10)}@heloyu-staff.example`;

/** Creates a staff member with the CLI (as for the first administrator) and returns the e-mailed code. */
export async function createStaff(role: Role, language: 'en' | 'ar' = 'en') {
  const email = staffEmail(role);
  python([
    '-m',
    'heloyu.cli',
    'create-staff',
    '--email',
    email,
    '--name',
    `E2E ${role}`,
    '--role',
    role,
    '--language',
    language,
  ]);
  return { email, code: await mailedCode(email) };
}

/** Two fictional onboarded app accounts; one reports the other. */
export function seedReport(category = 'threats', details = 'End-to-end test report') {
  return JSON.parse(python(['-m', 'tests.support.admin_e2e', 'report', category, details])) as {
    subject_id: string;
    subject_email: string;
  };
}

/** A fresh TOTP code that differs from the last one used (the API refuses a replayed code). */
async function freshCode(secret: string, used: string | null): Promise<string> {
  for (;;) {
    const code = totp(secret);
    if (code !== used) return code;
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
}

export interface Staff {
  email: string;
  secret: string;
  lastCode: string | null;
}

/** Sets the password from the invitation code, signs in and sets up TOTP: the full first sign-in, in the UI. */
export async function firstSignIn(page: Page, role: Role, lang: 'en' | 'ar' = 'en'): Promise<Staff> {
  const { email, code } = await createStaff(role, lang);
  await page.goto(`/${lang}/password`);
  const form = page.getByTestId('set-password-form');
  await form.locator('input[name="email"]').fill(email);
  await form.locator('input[name="code"]').fill(code);
  await form.locator('input[name="password"]').fill(STAFF_PASSWORD);
  await form.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(new RegExp(`/${lang}/sign-in\\?password=1`));
  await submitPassword(page, lang, email);
  await expect(page).toHaveURL(new RegExp(`/${lang}/sign-in/totp`));
  await page.getByTestId('totp-enrol').click();
  const secret = (await page.getByTestId('totp-secret').textContent())!.trim();
  const staff: Staff = { email, secret, lastCode: null };
  await enterCode(page, staff);
  await expect(page).toHaveURL(new RegExp(`/${lang}/dashboard`));
  return staff;
}

export async function submitPassword(page: Page, lang: string, email: string, password = STAFF_PASSWORD) {
  await page.goto(`/${lang}/sign-in`);
  const form = page.getByTestId('sign-in-form');
  await form.locator('input[name="email"]').fill(email);
  await form.locator('input[name="password"]').fill(password);
  await form.locator('button[type="submit"]').click();
}

export async function enterCode(page: Page, staff: Staff) {
  staff.lastCode = await freshCode(staff.secret, staff.lastCode);
  await page.getByTestId('totp-code').fill(staff.lastCode);
  await page.getByTestId('totp-code').press('Enter');
}
