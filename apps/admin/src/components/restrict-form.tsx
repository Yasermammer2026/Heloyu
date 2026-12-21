import { REPORT_CATEGORIES } from '@heloyu/api-client';

import { restrictAction } from '@/app/[lang]/actions';
import { Field, FormContext } from '@/components/ui';

export function RestrictForm({
  t,
  lang,
  back,
  userId,
  caseId,
}: {
  t: (key: string) => string;
  lang: string;
  back: string;
  userId: string;
  caseId: string | null;
}) {
  return (
    <form action={restrictAction} className="hy-form" data-testid="restrict-form">
      <h2>{t('accounts.restrict')}</h2>
      <FormContext lang={lang} back={back} />
      <input type="hidden" name="user_id" value={userId} />
      {caseId ? <input type="hidden" name="case_id" value={caseId} /> : null}
      <Field label={t('accounts.reason')}>
        <select className="hy-input" name="reason" required data-testid="restrict-reason">
          {REPORT_CATEGORIES.map((category) => (
            <option key={category} value={category}>
              {t(`categories.${category}`)}
            </option>
          ))}
        </select>
      </Field>
      <Field label={t('accounts.message')}>
        <textarea className="hy-input" name="message" maxLength={500} rows={3} />
      </Field>
      <Field label={t('accounts.days')}>
        <input className="hy-input" name="days" type="number" min={1} max={365} />
      </Field>
      <button className="hy-button danger" type="submit" data-testid="restrict">
        {t('accounts.restrict')}
      </button>
    </form>
  );
}
