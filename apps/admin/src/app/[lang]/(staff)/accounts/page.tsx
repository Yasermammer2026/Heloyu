import { RestrictForm } from '@/components/restrict-form';
import { Field, FormContext, Page, formatDate } from '@/components/ui';
import { staffPage } from '@/lib/staff-page';

import { liftAction } from '../../actions';

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default staffPage(
  'accounts',
  () => '/accounts',
  async ({ t, api, lang, me, query, path }) => {
    const q = query.q?.trim() ?? '';
    const account = q ? await api.findAccount(UUID.test(q) ? { id: q } : { email: q }) : null;
    const back = q ? `${path}?q=${encodeURIComponent(q)}` : path;
    const moderates = me.permissions.includes('safety');
    return (
      <Page title={t('accounts.title')} lead={t('accounts.lead')}>
        <form className="hy-inline" role="search">
          <Field label={t('accounts.query')}>
            <input
              className="hy-input"
              name="q"
              defaultValue={q}
              required
              dir="ltr"
              data-testid="account-query"
            />
          </Field>
          <button className="hy-button" type="submit">
            {t('accounts.search')}
          </button>
        </form>
        {account ? (
          <section className="hy-card" data-testid="account-card">
            <table className="hy-table">
              <tbody>
                <tr>
                  <th>ID</th>
                  <td className="hy-mono">{account.id}</td>
                </tr>
                <tr>
                  <th>{t('accounts.email')}</th>
                  <td className="hy-mono">{account.email ?? '—'}</td>
                </tr>
                <tr>
                  <th>{t('accounts.status')}</th>
                  <td data-testid="account-status">{t(`values.${account.status}`)}</td>
                </tr>
                <tr>
                  <th>{t('accounts.language')}</th>
                  <td>{account.language}</td>
                </tr>
                <tr>
                  <th>{t('accounts.created')}</th>
                  <td>{formatDate(account.created_at, lang)}</td>
                </tr>
                {account.fictional ? (
                  <tr>
                    <th>{t('accounts.fictional')}</th>
                    <td>✓</td>
                  </tr>
                ) : null}
                <tr>
                  <th>{t('accounts.activeCases')}</th>
                  <td>{account.active_cases}</td>
                </tr>
                <tr>
                  <th>{t('accounts.restriction')}</th>
                  <td data-testid="account-restriction">
                    {account.restriction
                      ? `${t(`categories.${account.restriction.reason}`)} · ${
                          account.restriction.ends_at
                            ? t('accounts.until', { date: formatDate(account.restriction.ends_at, lang) })
                            : t('accounts.untilReviewed')
                        }`
                      : t('accounts.noRestriction')}
                  </td>
                </tr>
              </tbody>
            </table>
            {moderates && account.restriction ? (
              <form action={liftAction}>
                <FormContext lang={lang} back={back} />
                <input type="hidden" name="restriction_id" value={account.restriction.id} />
                <button className="hy-button secondary" type="submit" data-testid="lift">
                  {t('accounts.lift')}
                </button>
              </form>
            ) : null}
            {moderates && !account.restriction ? (
              <RestrictForm t={t} lang={lang} back={back} userId={account.id} caseId={null} />
            ) : null}
          </section>
        ) : null}
      </Page>
    );
  },
);
