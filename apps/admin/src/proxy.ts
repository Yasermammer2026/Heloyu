import { isSupportedLanguage, resolveLanguage } from '@heloyu/localization';
import { NextResponse, type NextRequest } from 'next/server';

/** Sends paths without a language prefix to the visitor's preferred supported language. */
export function proxy(request: NextRequest) {
  const [, first] = request.nextUrl.pathname.split('/');
  if (first && isSupportedLanguage(first)) return;

  const preferred = (request.headers.get('accept-language') ?? '')
    .split(',')
    .map((part) => part.split(';')[0]?.trim() ?? '')
    .filter(Boolean);
  request.nextUrl.pathname = `/${resolveLanguage(preferred)}${request.nextUrl.pathname}`;
  return NextResponse.redirect(request.nextUrl);
}

export const config = {
  matcher: ['/((?!_next|favicon.ico).*)'],
};
