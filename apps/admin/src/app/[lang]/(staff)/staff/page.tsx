import { STAFF_ROLES } from '@heloyu/api-client/admin';

import { createStaffAction, resetMfaAction, updateStaffAction } from '@/app/[lang]/actions';
import { Field, FormContext, Page } from '@/components/ui';
import { staffPage } from '@/lib/staff-page';

export default staffPage(
  'staff',
  () => '/staff',
  async ({ t, api, lang, me, path }) => {
    const members = await api.staff();
    return (
      <Page title={t('staff.title')}>
        <table className="hy-table" data-testid="staff-list">
          <thead>
            <tr>
              <th>{t('staff.name')}</th>
              <th>{t('staff.email')}</th>
              <th>{t('staff.role')}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {members.map((member) => {
              const self = member.id === me.id;
              return (
                <tr key={member.id} data-testid={`staff-${member.email}`}>
                  <td>
                    {member.display_name} {self ? <span className="hy-pill">{t('staff.you')}</span> : null}{' '}
                    {member.active ? null : <span className="hy-pill">{t('staff.disabled')}</span>}
                  </td>
                  <td className="hy-mono">{member.email}</td>
                  <td>
                    {self ? (
                      t(`roles.${member.role}`)
                    ) : (
                      <form action={updateStaffAction} className="hy-inline">
                        <FormContext lang={lang} back={path} />
                        <input type="hidden" name="member_id" value={member.id} />
                        <select
                          className="hy-input"
                          name="role"
                          defaultValue={member.role}
                          aria-label={`${t('staff.role')}: ${member.display_name}`}>
                          {STAFF_ROLES.map((role) => (
                            <option key={role} value={role}>
                              {t(`roles.${role}`)}
                            </option>
                          ))}
                        </select>
                        <button className="hy-button secondary" type="submit">
                          {t('staff.changeRole')}
                        </button>
                      </form>
                    )}
                  </td>
                  <td>
                    {self ? null : (
                      <div className="hy-inline">
                        <form action={updateStaffAction}>
                          <FormContext lang={lang} back={path} />
                          <input type="hidden" name="member_id" value={member.id} />
                          <input type="hidden" name="active" value={member.active ? 'false' : 'true'} />
                          <button
                            className={member.active ? 'hy-button danger' : 'hy-button secondary'}
                            type="submit"
                            data-testid={`staff-toggle-${member.email}`}>
                            {member.active ? t('staff.disable') : t('staff.enable')}
                          </button>
                        </form>
                        <form action={resetMfaAction}>
                          <FormContext lang={lang} back={path} />
                          <input type="hidden" name="member_id" value={member.id} />
                          <button className="hy-button secondary" type="submit">
                            {t('staff.resetMfa')}
                          </button>
                        </form>
                      </div>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <form action={createStaffAction} className="hy-card hy-form" data-testid="add-staff">
          <h2>{t('staff.add')}</h2>
          <FormContext lang={lang} back={path} />
          <Field label={t('staff.name')}>
            <input className="hy-input" name="display_name" required maxLength={80} />
          </Field>
          <Field label={t('staff.email')}>
            <input className="hy-input" name="email" type="email" required dir="ltr" />
          </Field>
          <Field label={t('staff.role')}>
            <select className="hy-input" name="role" defaultValue="support">
              {STAFF_ROLES.map((role) => (
                <option key={role} value={role}>
                  {t(`roles.${role}`)}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t('staff.language')}>
            <select className="hy-input" name="language" defaultValue={lang}>
              <option value="en">English</option>
              <option value="ar">العربية</option>
            </select>
          </Field>
          <button className="hy-button" type="submit">
            {t('staff.create')}
          </button>
        </form>
      </Page>
    );
  },
);
