import type { SupportStatus } from '@heloyu/api-client/admin';
import Link from 'next/link';

import { updateSupportAction } from '@/app/[lang]/actions';
import { FormContext, Page, formatDate } from '@/components/ui';
import { staffPage } from '@/lib/staff-page';

const STATUSES: SupportStatus[] = ['open', 'answered', 'closed'];

export default staffPage(
  'support',
  () => '/support',
  async ({ t, api, lang, query, path }) => {
    const status = STATUSES.includes(query.status as SupportStatus)
      ? (query.status as SupportStatus)
      : 'open';
    const requests = await api.support(status);
    const back = `${path}?status=${status}`;
    return (
      <Page title={t('support.title')}>
        <nav className="hy-links">
          {STATUSES.map((value) => (
            <Link
              key={value}
              href={`${path}?status=${value}`}
              aria-current={value === status ? 'page' : undefined}>
              {t(`values.${value}`)}
            </Link>
          ))}
        </nav>
        {requests.length ? null : <p className="hy-lead">{t('support.empty')}</p>}
        {requests.map((request) => (
          <section className="hy-card" key={request.id} data-testid={`support-${request.id}`}>
            <p>
              {t('support.topic')}: {request.topic} · {t('support.language')}: {request.language} ·{' '}
              {formatDate(request.created_at, lang)}
            </p>
            {request.user_id ? <p className="hy-mono">{request.user_id}</p> : null}
            <blockquote dir="auto">{request.message}</blockquote>
            <form action={updateSupportAction} className="hy-inline">
              <FormContext lang={lang} back={back} />
              <input type="hidden" name="request_id" value={request.id} />
              {request.status === 'open' ? (
                <button className="hy-button" type="submit" name="status" value="answered">
                  {t('support.markAnswered')}
                </button>
              ) : null}
              {request.status !== 'closed' ? (
                <button className="hy-button secondary" type="submit" name="status" value="closed">
                  {t('support.close')}
                </button>
              ) : (
                <button className="hy-button secondary" type="submit" name="status" value="open">
                  {t('support.reopen')}
                </button>
              )}
            </form>
          </section>
        ))}
      </Page>
    );
  },
);
