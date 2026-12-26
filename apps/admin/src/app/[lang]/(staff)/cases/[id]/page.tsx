import type { CaseStatus } from '@heloyu/api-client/admin';

import { moveCaseAction } from '@/app/[lang]/actions';
import { RestrictForm } from '@/components/restrict-form';
import { Field, FormContext, Page, formatDate } from '@/components/ui';
import { staffPage } from '@/lib/staff-page';

/** Allowed moves (the API enforces the same state machine). */
const NEXT: Record<CaseStatus, CaseStatus[]> = {
  open: ['in_review', 'dismissed'],
  in_review: ['actioned', 'dismissed'],
  actioned: ['closed'],
  dismissed: ['closed'],
  closed: ['in_review'],
};

export default staffPage(
  'safety',
  (params) => `/cases/${params.id}`,
  async ({ t, api, lang, params, path }) => {
    const detail = await api.caseDetail(params.id ?? '');
    return (
      <Page title={`${t('cases.detail')} · ${t(`values.${detail.status}`)}`}>
        <section className="hy-card">
          <p>
            <span className={`hy-pill ${detail.severity}`}>{t(`values.${detail.severity}`)}</span>{' '}
            {t('cases.subjectStatus')}: {detail.subject_status ? t(`values.${detail.subject_status}`) : '—'}
          </p>
          {detail.subject_id ? (
            <p>
              {t('cases.subject')}:{' '}
              <a
                className="hy-mono"
                href={`/${lang}/accounts?q=${detail.subject_id}`}
                data-testid="case-subject">
                {detail.subject_id}
              </a>
            </p>
          ) : null}
          <h2>{t('cases.reportsTitle')}</h2>
          <table className="hy-table" data-testid="case-reports">
            <tbody>
              {detail.reports_list.map((report, index) => (
                <tr key={index}>
                  <td>{t(`categories.${report.category}`)}</td>
                  <td>
                    {report.details ?? '—'}
                    {report.hello ? <blockquote dir="auto">{report.hello}</blockquote> : null}
                    {report.page ? (
                      <section data-testid="case-page">
                        <strong>{t('cases.page')}</strong>
                        {Object.entries(report.page).map(([field, text]) => (
                          <p dir="auto" key={field}>
                            {text}
                          </p>
                        ))}
                      </section>
                    ) : null}
                  </td>
                  <td>{formatDate(report.created_at, lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {detail.resolution ? (
            <p>
              {t('cases.resolution')}: {detail.resolution}
            </p>
          ) : null}
        </section>
        {NEXT[detail.status].length ? (
          <form action={moveCaseAction} className="hy-card hy-form" data-testid="move-form">
            <FormContext lang={lang} back={path} />
            <input type="hidden" name="case_id" value={detail.id} />
            <Field label={t('cases.move')}>
              <select className="hy-input" name="to" data-testid="move-to">
                {NEXT[detail.status].map((value) => (
                  <option key={value} value={value}>
                    {t(`values.${value}`)}
                  </option>
                ))}
              </select>
            </Field>
            <Field label={t('cases.resolution')}>
              <textarea className="hy-input" name="resolution" maxLength={1000} rows={2} />
            </Field>
            <button className="hy-button" type="submit" data-testid="move">
              {t('cases.move')}
            </button>
          </form>
        ) : null}
        {detail.subject_id && detail.status === 'in_review' && !detail.subject_restriction ? (
          <section className="hy-card">
            <RestrictForm t={t} lang={lang} back={path} userId={detail.subject_id} caseId={detail.id} />
          </section>
        ) : null}
        <section className="hy-card">
          <h2>{t('cases.history')}</h2>
          <ol>
            {detail.events.map((event, index) => (
              <li key={index}>
                {formatDate(event.created_at, lang)} · {t(`cases.events.${event.kind}`)}
                {event.to_status ? ` → ${t(`values.${event.to_status}`)}` : ''}
                {event.kind === 'restriction_applied' && event.note
                  ? ` · ${t(`categories.${event.note}`)}`
                  : ''}
                {event.kind === 'status_changed' && event.note ? ` · ${event.note}` : ''}
              </li>
            ))}
          </ol>
        </section>
      </Page>
    );
  },
);
