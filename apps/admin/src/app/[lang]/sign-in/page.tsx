import { isSupportedLanguage, type Language } from '@heloyu/localization';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { Suspense } from 'react';

import { Field, Notice } from '@/components/ui';
import { translator } from '@/lib/messages';

import { signInAction } from '../actions';

export default async function SignInPage({ params, searchParams }: PageProps<'/[lang]/sign-in'>) {
  const { lang } = await params;
  if (!isSupportedLanguage(lang)) notFound();
  return (
    <Suspense fallback={null}>
      <SignIn lang={lang} searchParams={searchParams} />
    </Suspense>
  );
}

async function SignIn({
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
      <form action={signInAction} className="hy-card" data-testid="sign-in-form">
        <p className="hy-brand">{t('brand')}</p>
        <h1>{t('signIn.title')}</h1>
        <p className="hy-lead">{t('signIn.lead')}</p>
        <Notice
          t={t}
          error={typeof query.error === 'string' ? query.error : undefined}
          done={query.password ? t('password.done') : undefined}
        />
        <input type="hidden" name="lang" value={lang} />
        <Field label={t('signIn.email')}>
          <input className="hy-input" name="email" type="email" autoComplete="username" required dir="ltr" />
        </Field>
        <Field label={t('signIn.password')}>
          <input
            className="hy-input"
            name="password"
            type="password"
            autoComplete="current-password"
            required
          />
        </Field>
        <button className="hy-button" type="submit">
          {t('signIn.submit')}
        </button>
        <div className="hy-links">
          <Link href={`/${lang}/password`}>{t('signIn.setPassword')}</Link>
          <Link href={`/${lang === 'en' ? 'ar' : 'en'}/sign-in`}>
            {lang === 'en' ? 'العربية' : 'English'}
          </Link>
        </div>
      </form>
    </main>
  );
}
