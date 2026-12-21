import { createApiClient } from '@heloyu/api-client';
import { isSupportedLanguage, type Language } from '@heloyu/localization';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { connection } from 'next/server';
import { Suspense } from 'react';

import { env } from '@/lib/env';
import { getTranslator } from '@/lib/i18n';

/** Phase 2 foundation page: proves shared packages and API connectivity. Not a product screen. */
export default async function AdminHome({ params }: PageProps<'/[lang]'>) {
  const { lang } = await params;
  if (!isSupportedLanguage(lang)) notFound();
  const t = getTranslator(lang);

  return (
    <main style={{ padding: 'var(--hy-space-lg)', display: 'grid', gap: 'var(--hy-space-md)' }}>
      <h1 style={{ margin: 0, color: 'var(--hy-color-you)' }}>{t('appName')} admin</h1>
      <p style={{ margin: 0 }}>{t('tagline')}</p>
      <Suspense fallback={<p data-testid="api-status">{t('apiStatus.checking')}</p>}>
        <ApiStatus lang={lang} />
      </Suspense>
      <Link
        href={`/${lang}/sign-in`}
        data-testid="staff-sign-in"
        style={{ color: 'var(--hy-color-interactive)' }}>
        {lang === 'ar' ? 'دخول الموظفين' : 'Staff sign-in'}
      </Link>
    </main>
  );
}

async function ApiStatus({ lang }: { lang: Language }) {
  await connection(); // always checked at request time, never cached
  const t = getTranslator(lang);
  const ok = await createApiClient({ baseUrl: env.apiUrl, timeoutMs: 3000 })
    .getHealth()
    .then(() => true)
    .catch(() => false);
  return (
    <p data-testid="api-status" style={{ margin: 0, color: ok ? 'var(--hy-color-partner)' : 'inherit' }}>
      {t(ok ? 'apiStatus.ok' : 'apiStatus.unreachable')}
    </p>
  );
}
