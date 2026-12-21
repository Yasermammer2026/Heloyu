import 'server-only';

import { ApiError } from '@heloyu/api-client';
import { createAdminClient, type StaffMe, type StaffTokens } from '@heloyu/api-client/admin';
import type { Language } from '@heloyu/localization';
import { cookies, headers } from 'next/headers';
import { redirect } from 'next/navigation';
import { cache } from 'react';

import { env } from '@/lib/env';

/**
 * Staff sessions live only in httpOnly, SameSite=Strict cookies on the admin server: the browser never sees a
 * token. `PENDING` holds the first-step (password-only) session for the TOTP page, for 10 minutes at most.
 */
export const ACCESS = 'hy_admin_at';
export const REFRESH = 'hy_admin_rt';
export const PENDING = 'hy_admin_pending';
const REFRESH_MAX_AGE = 60 * 60 * 12; // a working day; GoTrue's own inactivity limits still apply
const PENDING_MAX_AGE = 60 * 10;

/** Secure everywhere except plain-HTTP loopback (local development and the end-to-end tests). */
export async function secureCookies(): Promise<boolean> {
  const list = await headers();
  const host = (list.get('x-forwarded-host') ?? list.get('host') ?? '').toLowerCase();
  const proto = list.get('x-forwarded-proto');
  const loopback = /^(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/.test(host);
  return proto === 'https' || !loopback;
}

const base = (secure: boolean) => ({ httpOnly: true, sameSite: 'strict' as const, secure, path: '/' });

export async function storeSession(tokens: StaffTokens): Promise<void> {
  const jar = await cookies();
  const secure = await secureCookies();
  jar.set(ACCESS, tokens.access_token, { ...base(secure), maxAge: tokens.expires_in });
  jar.set(REFRESH, tokens.refresh_token, { ...base(secure), maxAge: REFRESH_MAX_AGE });
  jar.delete(PENDING);
}

export interface Pending {
  token: string;
  mfa: 'enrol' | 'verify';
  factorId: string | null;
  email: string;
}

export async function storePending(pending: Pending): Promise<void> {
  const jar = await cookies();
  jar.set(PENDING, JSON.stringify(pending), { ...base(await secureCookies()), maxAge: PENDING_MAX_AGE });
}

export async function readPending(): Promise<Pending | null> {
  const raw = (await cookies()).get(PENDING)?.value;
  if (!raw) return null;
  try {
    const value = JSON.parse(raw) as Pending;
    return typeof value.token === 'string' ? value : null;
  } catch {
    return null;
  }
}

export async function clearSession(): Promise<void> {
  const jar = await cookies();
  jar.delete(ACCESS);
  jar.delete(REFRESH);
  jar.delete(PENDING);
}

/** A client carrying this request's staff token (refreshed by the proxy before it expires). */
export async function staffClient() {
  const token = (await cookies()).get(ACCESS)?.value ?? null;
  return createAdminClient({ baseUrl: env.apiUrl, accessToken: token });
}

export function anonymousClient(accessToken: string | null = null) {
  return createAdminClient({ baseUrl: env.apiUrl, accessToken });
}

/** The signed-in staff member, or a redirect to sign-in. */
export const requireStaff = cache(async (lang: Language): Promise<StaffMe> => {
  if (!(await cookies()).get(ACCESS)?.value) redirect(`/${lang}/sign-in`);
  try {
    return await (await staffClient()).me();
  } catch (error) {
    if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
      redirect(`/${lang}/sign-in?error=session_expired`);
    }
    throw error;
  }
});
