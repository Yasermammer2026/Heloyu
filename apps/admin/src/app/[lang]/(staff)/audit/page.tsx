import Link from 'next/link';

import { Field, Page, formatDate } from '@/components/ui';
import { staffPage } from '@/lib/staff-page';

const PAGE = 50;

export default staffPage(
  'audit',
  () => '/audit',
  async ({ t, api, lang, query, path }) => {
    const action = query.action?.trim() || undefined;
    const events = await api.audit({ action, before: query.before, limit: String(PAGE) });
    const last = events.at(-1);
    const older = new URLSearchParams({
      ...(action ? { action } : {}),
      ...(last ? { before: last.occurred_at } : {}),
    });
    return (
      <Page title={t('audit.title')}>
        <form className="hy-inline">
          <Field label={t('audit.filter')}>
            <input
              className="hy-input hy-mono"
              name="action"
              defaultValue={action ?? ''}
              placeholder="staff."
            />
          </Field>
          <button className="hy-button secondary" type="submit">
            {t('audit.apply')}
          </button>
        </form>
        <table className="hy-table" data-testid="audit">
          <thead>
            <tr>
              <th>{t('audit.when')}</th>
              <th>{t('audit.actor')}</th>
              <th>{t('audit.action')}</th>
              <th>{t('audit.subject')}</th>
              <th>{t('audit.details')}</th>
            </tr>
          </thead>
          <tbody>
            {events.map((event) => (
              <tr key={event.id}>
                <td>{formatDate(event.occurred_at, lang)}</td>
                <td className="hy-mono">
                  {event.actor_type}
                  {event.actor_id ? ` ${event.actor_id.slice(0, 8)}` : ''}
                </td>
                <td className="hy-mono">{event.action}</td>
                <td className="hy-mono">
                  {event.subject_type ?? ''}
                  {event.subject_id ? ` ${event.subject_id.slice(0, 8)}` : ''}
                </td>
                <td className="hy-mono">
                  {Object.keys(event.details).length ? JSON.stringify(event.details) : ''}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {events.length === PAGE && last ? (
          <Link href={`${path}?${older.toString()}`}>{t('audit.older')}</Link>
        ) : null}
      </Page>
    );
  },
);
