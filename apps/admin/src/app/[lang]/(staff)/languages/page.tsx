import { updateLanguageAction } from '@/app/[lang]/actions';
import { FormContext, Page } from '@/components/ui';
import { staffPage } from '@/lib/staff-page';

const STATUSES = ['open', 'waitlist', 'closed'] as const;

export default staffPage(
  'catalogue',
  () => '/languages',
  async ({ t, api, lang, path }) => {
    const languages = await api.languages();
    return (
      <Page title={t('languages.title')} lead={t('languages.lead')}>
        <table className="hy-table" data-testid="languages">
          <thead>
            <tr>
              <th>{t('languages.code')}</th>
              <th>{t('languages.name')}</th>
              <th>{t('languages.waiting')}</th>
              <th>{t('languages.told')}</th>
              <th>{t('languages.status')}</th>
            </tr>
          </thead>
          <tbody>
            {languages.map((language) => (
              <tr key={language.code}>
                <td className="hy-mono">{language.code}</td>
                <td>
                  {language.name} · <bdi>{language.native_name}</bdi>
                </td>
                <td>{language.waiting}</td>
                <td>{language.told}</td>
                <td>
                  <form action={updateLanguageAction} className="hy-inline">
                    <FormContext lang={lang} back={path} />
                    <input type="hidden" name="code" value={language.code} />
                    <select
                      className="hy-input"
                      name="matching_status"
                      defaultValue={language.matching_status}
                      aria-label={`${t('languages.status')}: ${language.name}`}
                      data-testid={`language-status-${language.code}`}>
                      {STATUSES.map((value) => (
                        <option key={value} value={value}>
                          {t(`values.${value}`)}
                        </option>
                      ))}
                    </select>
                    <button
                      className="hy-button secondary"
                      type="submit"
                      data-testid={`language-save-${language.code}`}>
                      {t('languages.save')}
                    </button>
                  </form>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Page>
    );
  },
);
