import 'server-only';

import { ApiError } from '@heloyu/api-client';
import type { AdminClient, Permission, StaffMe } from '@heloyu/api-client/admin';
import { isSupportedLanguage, type Language } from '@heloyu/localization';
import { notFound, redirect } from 'next/navigation';
import { Suspense, type ReactNode } from 'react';

import { Notice } from '@/components/ui';
import { translator, type Translate } from '@/lib/messages';
import { requireStaff, staffClient } from '@/lib/session';

export interface StaffContext {
  lang: Language;
  t: Translate;
  me: StaffMe;
  api: AdminClient;
  params: Record<string, string>;
  query: Record<string, string | undefined>;
  /** This page's path, for forms to come back to. */
  path: string;
}

interface Props {
  params: Promise<Record<string, string | string[] | undefined>>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}

function flat(record: Record<string, string | string[] | undefined>): Record<string, string | undefined> {
  return Object.fromEntries(
    Object.entries(record).map(([key, value]) => [key, Array.isArray(value) ? value[0] : value]),
  );
}

/**
 * A staff page: signed-in member required (else sign-in), the page's permission checked here for a clear
 * message (the API enforces it again), and API failures shown as a notice instead of an error page.
 */
export function staffPage(
  permission: Permission,
  path: (params: Record<string, string>) => string,
  render: (context: StaffContext) => Promise<ReactNode>,
) {
  async function Body({ props }: { props: Props }) {
    const params = flat(await props.params) as Record<string, string>;
    const lang = params.lang ?? '';
    if (!isSupportedLanguage(lang)) notFound();
    const t = translator(lang);
    const me = await requireStaff(lang);
    if (!me.permissions.includes(permission)) {
      return <Notice t={t} error="missing_permission" />;
    }
    const query = flat(await props.searchParams);
    const context: StaffContext = {
      lang,
      t,
      me,
      api: await staffClient(),
      params,
      query,
      path: `/${lang}${path(params)}`,
    };
    let failure: string | null = null;
    let content: ReactNode = null;
    try {
      content = await render(context);
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
      failure = error.status === 401 ? 'session_expired' : error.code;
    }
    if (failure === 'session_expired') redirect(`/${lang}/sign-in?error=session_expired`);
    return (
      <>
        <Notice
          t={t}
          error={failure ?? query.error}
          done={!failure && query.done ? (lang === 'ar' ? 'تم.' : 'Done.') : undefined}
        />
        {content}
      </>
    );
  }
  return function StaffPage(props: Props) {
    return (
      <Suspense fallback={<p className="hy-lead">…</p>}>
        <Body props={props} />
      </Suspense>
    );
  };
}
