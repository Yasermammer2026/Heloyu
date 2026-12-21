import { decideAppealAction } from '@/app/[lang]/actions';
import { Field, FormContext, Page, formatDate } from '@/components/ui';
import { staffPage } from '@/lib/staff-page';

export default staffPage(
  'safety',
  () => '/appeals',
  async ({ t, api, lang, path }) => {
    const appeals = await api.appeals();
    return (
      <Page title={t('appeals.title')} lead={t('appeals.lead')}>
        {appeals.length ? null : (
          <p className="hy-lead" data-testid="appeals-empty">
            {t('appeals.empty')}
          </p>
        )}
        {appeals.map((appeal) => (
          <section className="hy-card" key={appeal.id} data-testid={`appeal-${appeal.id}`}>
            <p>
              {t('appeals.reason')}: {t(`categories.${appeal.reason}`)} ·{' '}
              {formatDate(appeal.created_at, lang)}
            </p>
            <p className="hy-mono">{appeal.user_id}</p>
            <blockquote>{appeal.message}</blockquote>
            {appeal.restricted_by_you ? (
              <p className="hy-notice">{t('appeals.yours')}</p>
            ) : (
              <form action={decideAppealAction} className="hy-form">
                <FormContext lang={lang} back={path} />
                <input type="hidden" name="appeal_id" value={appeal.id} />
                <Field label={t('appeals.note')}>
                  <textarea className="hy-input" name="note" maxLength={1000} rows={2} />
                </Field>
                <div className="hy-inline">
                  <button className="hy-button secondary" type="submit" name="outcome" value="upheld">
                    {t('appeals.upheld')}
                  </button>
                  <button
                    className="hy-button"
                    type="submit"
                    name="outcome"
                    value="overturned"
                    data-testid="overturn">
                    {t('appeals.overturned')}
                  </button>
                </div>
              </form>
            )}
          </section>
        ))}
      </Page>
    );
  },
);
