import { ApiError } from '@heloyu/api-client';
import { createAdminClient } from '@heloyu/api-client/admin';
import { isSupportedLanguage, resolveLanguage } from '@heloyu/localization';
import { NextResponse, type NextRequest } from 'next/server';

const ACCESS = 'hy_admin_at';
const REFRESH = 'hy_admin_rt';
const REFRESH_MAX_AGE = 60 * 60 * 12;
const EARLY_SECONDS = 60;

/** Seconds until the access token expires (read only, never trusted for authorisation: the API verifies). */
function secondsLeft(token: string | undefined): number {
  const payload = token?.split('.')[1];
  if (!payload) return 0;
  try {
    const { exp } = JSON.parse(Buffer.from(payload, 'base64url').toString('utf8')) as { exp?: number };
    return typeof exp === 'number' ? exp - Math.floor(Date.now() / 1000) : 0;
  } catch {
    return 0;
  }
}

function secure(request: NextRequest): boolean {
  const host = request.headers.get('host') ?? '';
  const loopback = /^(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/.test(host);
  return request.nextUrl.protocol === 'https:' || !loopback;
}

/**
 * Sends paths without a language prefix to the visitor's preferred supported language, and renews a staff
 * session shortly before its access token expires (server components can't set cookies).
 */
export async function proxy(request: NextRequest) {
  const [, first] = request.nextUrl.pathname.split('/');
  if (!first || !isSupportedLanguage(first)) {
    const preferred = (request.headers.get('accept-language') ?? '')
      .split(',')
      .map((part) => part.split(';')[0]?.trim() ?? '')
      .filter(Boolean);
    request.nextUrl.pathname = `/${resolveLanguage(preferred)}${request.nextUrl.pathname}`;
    return NextResponse.redirect(request.nextUrl);
  }

  const refreshToken = request.cookies.get(REFRESH)?.value;
  if (!refreshToken || secondsLeft(request.cookies.get(ACCESS)?.value) > EARLY_SECONDS) return;
  try {
    const tokens = await createAdminClient({
      baseUrl: process.env.API_URL ?? 'http://localhost:8000',
      timeoutMs: 5000,
    }).refresh(refreshToken);
    request.cookies.set(ACCESS, tokens.access_token);
    request.cookies.set(REFRESH, tokens.refresh_token);
    const response = NextResponse.next({ request });
    const options = { httpOnly: true, sameSite: 'strict' as const, secure: secure(request), path: '/' };
    response.cookies.set(ACCESS, tokens.access_token, { ...options, maxAge: tokens.expires_in });
    response.cookies.set(REFRESH, tokens.refresh_token, { ...options, maxAge: REFRESH_MAX_AGE });
    return response;
  } catch (error) {
    // The API unreachable: keep the session and let the page show it. Refused: sign in again.
    if (!(error instanceof ApiError) || error.status !== 401) return;
    const response = NextResponse.next();
    response.cookies.delete(ACCESS);
    response.cookies.delete(REFRESH);
    return response;
  }
}

export const config = {
  matcher: ['/((?!_next|favicon.ico).*)'],
};
