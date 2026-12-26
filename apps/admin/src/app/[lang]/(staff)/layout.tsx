import type { Permission } from '@heloyu/api-client/admin';
import { isSupportedLanguage, type Language } from '@heloyu/localization';
import { notFound } from 'next/navigation';
import { Suspense } from 'react';

import '../admin.css';
import { translator } from '@/lib/messages';
import { requireStaff } from '@/lib/session';

import { signOutAction } from '../actions';
import { StaffNav } from './staff-nav';

const ITEMS: { href: string; key: string; permission: Permission }[] = [
  { href: 'dashboard', key: 'dashboard', permission: 'overview' },
  { href: 'matching', key: 'matching', permission: 'overview' },
  { href: 'accounts', key: 'accounts', permission: 'accounts' },
  { href: 'cases', key: 'cases', permission: 'safety' },
  { href: 'appeals', key: 'appeals', permission: 'safety' },
  { href: 'support', key: 'support', permission: 'support' },
  { href: 'languages', key: 'languages', permission: 'catalogue' },
  { href: 'universities', key: 'universities', permission: 'catalogue' },
  { href: 'staff', key: 'staff', permission: 'staff' },
  { href: 'audit', key: 'audit', permission: 'audit' },
];

export default async function StaffLayout({ children, params }: LayoutProps<'/[lang]'>) {
  const { lang } = await params;
  if (!isSupportedLanguage(lang)) notFound();
  return (
    <div className="hy-shell">
      <Suspense fallback={<nav className="hy-nav" />}>
        <Navigation lang={lang} />
      </Suspense>
      <main className="hy-main">{children}</main>
    </div>
  );
}

async function Navigation({ lang }: { lang: Language }) {
  const t = translator(lang);
  const me = await requireStaff(lang);
  const items = ITEMS.filter((item) => me.permissions.includes(item.permission)).map((item) => ({
    href: `/${lang}/${item.href}`,
    label: t(`nav.${item.key}`),
  }));
  return (
    <nav className="hy-nav" aria-label={t('brand')}>
      <p className="hy-brand">{t('brand')}</p>
      <StaffNav items={items} />
      <div className="hy-who">
        <span data-testid="staff-name">{me.display_name}</span>
        <span data-testid="staff-role">{t(`roles.${me.role}`)}</span>
        <a href={`/${lang === 'en' ? 'ar' : 'en'}/dashboard`}>{lang === 'en' ? 'العربية' : 'English'}</a>
        <form action={signOutAction}>
          <input type="hidden" name="lang" value={lang} />
          <button className="hy-button" type="submit" data-testid="sign-out">
            {t('nav.signOut')}
          </button>
        </form>
      </div>
    </nav>
  );
}
