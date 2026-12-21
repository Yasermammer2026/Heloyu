import {
  addInviteAction,
  addUniversityAction,
  revokeInviteAction,
  updateUniversityAction,
} from '@/app/[lang]/actions';
import { Field, FormContext, Page, formatDate } from '@/components/ui';
import { staffPage } from '@/lib/staff-page';

export default staffPage(
  'catalogue',
  () => '/universities',
  async ({ t, api, lang, path }) => {
    const universities = await api.universities();
    return (
      <Page title={t('universities.title')}>
        {universities.map((university) => (
          <section
            className="hy-card"
            key={university.id}
            data-testid={`university-${university.short_name}`}>
            <h2>
              {university.name} · {university.country}
              {university.city ? ` · ${university.city}` : ''}
            </h2>
            <p>
              <span className="hy-pill">{t(`values.${university.status}`)}</span> {t('universities.members')}:{' '}
              {university.members} · <span className="hy-mono">{university.domains.join(', ')}</span>
            </p>
            <form action={updateUniversityAction}>
              <FormContext lang={lang} back={path} />
              <input type="hidden" name="university_id" value={university.id} />
              <input
                type="hidden"
                name="status"
                value={university.status === 'active' ? 'paused' : 'active'}
              />
              <button className="hy-button secondary" type="submit">
                {university.status === 'active' ? t('universities.pause') : t('universities.resume')}
              </button>
            </form>
            <h2>{t('universities.invites')}</h2>
            {university.invites.length ? (
              <table className="hy-table">
                <tbody>
                  {university.invites.map((invite) => (
                    <tr key={invite.id}>
                      <td className="hy-mono">{invite.slug}</td>
                      <td>{invite.label ?? ''}</td>
                      <td>{invite.expires_at ? formatDate(invite.expires_at, lang) : '∞'}</td>
                      <td>
                        {t('universities.uses')}: {invite.attributions}
                      </td>
                      <td>
                        {invite.revoked_at ? (
                          t('universities.revoked')
                        ) : (
                          <form action={revokeInviteAction}>
                            <FormContext lang={lang} back={path} />
                            <input type="hidden" name="invite_id" value={invite.id} />
                            <button className="hy-button secondary" type="submit">
                              {t('universities.revoke')}
                            </button>
                          </form>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : null}
            <form action={addInviteAction} className="hy-inline">
              <FormContext lang={lang} back={path} />
              <input type="hidden" name="university_id" value={university.id} />
              <Field label={t('universities.label')}>
                <input className="hy-input" name="label" maxLength={80} />
              </Field>
              <Field label={t('universities.days')}>
                <input className="hy-input" name="days" type="number" min={1} max={365} />
              </Field>
              <button className="hy-button" type="submit">
                {t('universities.newInvite')}
              </button>
            </form>
          </section>
        ))}
        <form action={addUniversityAction} className="hy-card hy-form" data-testid="add-university">
          <h2>{t('universities.add')}</h2>
          <FormContext lang={lang} back={path} />
          <Field label={t('universities.name')}>
            <input className="hy-input" name="name" required maxLength={120} />
          </Field>
          <Field label={t('universities.shortName')}>
            <input className="hy-input" name="short_name" required maxLength={40} />
          </Field>
          <Field label={t('universities.city')}>
            <input className="hy-input" name="city" maxLength={80} />
          </Field>
          <Field label={t('universities.country')}>
            <input
              className="hy-input"
              name="country"
              required
              pattern="[A-Za-z]{2}"
              maxLength={2}
              dir="ltr"
            />
          </Field>
          <Field label={t('universities.domains')}>
            <input className="hy-input" name="domains" required dir="ltr" />
          </Field>
          <button className="hy-button" type="submit">
            {t('universities.add')}
          </button>
        </form>
      </Page>
    );
  },
);
