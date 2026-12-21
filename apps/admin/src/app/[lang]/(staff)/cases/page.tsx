import { CASE_STATUSES, type CaseStatus } from '@heloyu/api-client/admin';
import Link from 'next/link';

import { Page, formatDate } from '@/components/ui';
import { staffPage } from '@/lib/staff-page';

export default staffPage(
  'safety',
  () => '/cases',
  async ({ t, api, lang, query }) => {
    const status = CASE_STATUSES.includes(query.status as CaseStatus)
      ? (query.status as CaseStatus)
      : undefined;
    const cases = await api.cases(status);
    return (
      <Page title={t('cases.title')}>
        <nav className="hy-links" aria-label={t('cases.status')}>
          <Link href={`/${lang}/cases`} aria-current={!status ? 'page' : undefined}>
            {t('cases.active')}
          </Link>
          {CASE_STATUSES.map((value) => (
            <Link
              key={value}
              href={`/${lang}/cases?status=${value}`}
              aria-current={status === value ? 'page' : undefined}>
              {t(`values.${value}`)}
            </Link>
          ))}
        </nav>
        {cases.length ? (
          <table className="hy-table" data-testid="cases">
            <thead>
              <tr>
                <th>{t('cases.severity')}</th>
                <th>{t('cases.status')}</th>
                <th>{t('cases.reports')}</th>
                <th>{t('cases.opened')}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {cases.map((item) => (
                <tr key={item.id}>
                  <td>
                    <span className={`hy-pill ${item.severity}`}>{t(`values.${item.severity}`)}</span>
                  </td>
                  <td>{t(`values.${item.status}`)}</td>
                  <td>{item.reports}</td>
                  <td>{formatDate(item.opened_at, lang)}</td>
                  <td>
                    <Link href={`/${lang}/cases/${item.id}`} data-testid={`case-${item.id}`}>
                      {t('cases.open')}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="hy-lead" data-testid="cases-empty">
            {t('cases.empty')}
          </p>
        )}
      </Page>
    );
  },
);
