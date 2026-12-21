import type { ReactNode } from 'react';

import { errorText, type Translate } from '@/lib/messages';

/** Plain, server-rendered building blocks for the staff screens (no client JavaScript). */

export function Notice({
  t,
  error,
  done,
}: {
  t: Translate;
  error?: string | undefined;
  done?: string | undefined;
}) {
  if (error)
    return (
      <p className="hy-notice error" role="alert" data-testid="notice-error">
        {errorText(t, error)}
      </p>
    );
  if (done)
    return (
      <p className="hy-notice ok" role="status" data-testid="notice-done">
        {done}
      </p>
    );
  return null;
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="hy-field">
      {label}
      {children}
    </label>
  );
}

/** Hidden fields every action needs: the language and where to come back to. */
export function FormContext({ lang, back }: { lang: string; back: string }) {
  return (
    <>
      <input type="hidden" name="lang" value={lang} />
      <input type="hidden" name="back" value={back} />
    </>
  );
}

export function Page({ title, lead, children }: { title: string; lead?: string; children: ReactNode }) {
  return (
    <>
      <h1>{title}</h1>
      {lead ? <p className="hy-lead">{lead}</p> : null}
      {children}
    </>
  );
}

export function formatDate(iso: string | null | undefined, lang: string): string {
  if (!iso) return '';
  return new Intl.DateTimeFormat(lang, { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }).format(
    new Date(iso),
  );
}
