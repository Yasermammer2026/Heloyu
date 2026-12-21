import { isSupportedLanguage, type Language } from '@heloyu/localization';
import Link from 'next/link';
import { notFound, redirect } from 'next/navigation';
import { Suspense } from 'react';

import { Field, Notice } from '@/components/ui';
import { englishMessages, translator } from '@/lib/messages';
import { readPending } from '@/lib/session';

import { verifyAction } from '../../actions';
import { TotpEnrol } from './totp-enrol';

export default async function TotpPage({ params, searchParams }: PageProps<'/[lang]/sign-in/totp'>) {
  const { lang } = await params;
  if (!isSupportedLanguage(lang)) notFound();
  return (
    <Suspense fallback={null}>
      <Totp lang={lang} searchParams={searchParams} />
    </Suspense>
  );
}

async function Totp({
  lang,
  searchParams,
}: {
  lang: Language;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const t = translator(lang);
  const pending = await readPending();
  if (!pending) redirect(`/${lang}/sign-in?error=session_expired`);
  const query = await searchParams;
  const error = typeof query.error === 'string' ? query.error : undefined;
  return (
    <main className="hy-auth">
      <div className="hy-card" data-testid="totp-card">
        <p className="hy-brand">{t('brand')}</p>
        <h1>{t('totp.title')}</h1>
        <Notice t={t} error={error} />
        {pending.mfa === 'enrol' ? (
          <TotpEnrol
            lang={lang}
            labels={{
              lead: t('totp.enrolLead'),
              enrol: t('totp.enrol'),
              scan: t('totp.scan'),
              key: t('totp.key'),
              code: t('totp.code'),
              verify: t('totp.verify'),
            }}
            errors={Object.fromEntries(
              Object.keys(englishMessages.errors).map((code) => [code, t(`errors.${code}`)]),
            )}
          />
        ) : (
          <form action={verifyAction} className="hy-form">
            <p className="hy-lead">{t('totp.verifyLead')}</p>
            <input type="hidden" name="lang" value={lang} />
            <Field label={t('totp.code')}>
              <input
                className="hy-input hy-mono"
                name="code"
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="\d{6}"
                maxLength={6}
                required
                data-testid="totp-code"
              />
            </Field>
            <button className="hy-button" type="submit">
              {t('totp.verify')}
            </button>
          </form>
        )}
        <div className="hy-links">
          <Link href={`/${lang}/sign-in`}>{t('totp.restart')}</Link>
        </div>
      </div>
    </main>
  );
}
