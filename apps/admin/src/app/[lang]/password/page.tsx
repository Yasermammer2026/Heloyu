import { isSupportedLanguage, type Language } from '@heloyu/localization';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { Suspense } from 'react';

import { Field, Notice } from '@/components/ui';
import { translator } from '@/lib/messages';

import { forgotPasswordAction, setPasswordAction } from '../actions';

export default async function PasswordPage({ params, searchParams }: PageProps<'/[lang]/password'>) {
  const { lang } = await params;
  if (!isSupportedLanguage(lang)) notFound();
  return (
    <Suspense fallback={null}>
      <Password lang={lang} searchParams={searchParams} />
    </Suspense>
  );
}

async function Password({
  lang,
  searchParams,
}: {
  lang: Language;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const t = translator(lang);
  const query = await searchParams;
  return (
    <main className="hy-auth">
      <div className="hy-card">
        <p className="hy-brand">{t('brand')}</p>
        <h1>{t('password.title')}</h1>
        <Notice
          t={t}
          error={typeof query.error === 'string' ? query.error : undefined}
          done={query.sent ? t('password.sent') : undefined}
        />
        <form action={setPasswordAction} className="hy-form" data-testid="set-password-form">
          <p className="hy-lead">{t('password.lead')}</p>
          <input type="hidden" name="lang" value={lang} />
          <Field label={t('password.email')}>
            <input
              className="hy-input"
              name="email"
              type="email"
              autoComplete="username"
              required
              dir="ltr"
            />
          </Field>
          <Field label={t('password.code')}>
            <input
              className="hy-input hy-mono"
              name="code"
              inputMode="numeric"
              pattern="\d{6}"
              maxLength={6}
              required
            />
          </Field>
          <Field label={t('password.password')}>
            <input
              className="hy-input"
              name="password"
              type="password"
              autoComplete="new-password"
              minLength={10}
              required
            />
          </Field>
          <button className="hy-button" type="submit">
            {t('password.submit')}
          </button>
        </form>
        <form action={forgotPasswordAction} className="hy-form">
          <p className="hy-lead">{t('password.forgotLead')}</p>
          <input type="hidden" name="lang" value={lang} />
          <Field label={t('password.email')}>
            <input className="hy-input" name="email" type="email" required dir="ltr" />
          </Field>
          <button className="hy-button secondary" type="submit">
            {t('password.send')}
          </button>
        </form>
        <div className="hy-links">
          <Link href={`/${lang}/sign-in`}>{t('signIn.title')}</Link>
        </div>
      </div>
    </main>
  );
}
