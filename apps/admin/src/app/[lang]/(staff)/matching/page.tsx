import type { MatchingOverview } from '@heloyu/api-client/admin';

import { setSwitchAction } from '@/app/[lang]/actions';
import { Field, FormContext, formatDate, Page } from '@/components/ui';
import type { Translate } from '@/lib/messages';
import { staffPage } from '@/lib/staff-page';

/** Matching health in aggregates only (Phase 4). A null count is a group of 1 to 4 people, hidden on purpose. */
export default staffPage(
  'overview',
  () => '/matching',
  async ({ t, api, lang, path, me }) => {
    const overview = await api.matching();
    const canSwitch = me.permissions.includes('switches');
    const shown = (value: number | null) => (value === null ? t('matching.hidden') : String(value));
    return (
      <Page title={t('matching.title')} lead={t('matching.lead')}>
        <p className="hy-lead" data-testid="matching-generated">
          {t('matching.generated', { when: formatDate(overview.generated_at, lang) })} ·{' '}
          {t('matching.setting')}:{' '}
          <strong data-testid="matching-setting">
            {overview.matching_enabled ? t('matching.on') : t('matching.off')}
          </strong>
        </p>

        <section className="hy-card" data-testid="switches">
          <h2>{t('matching.switches')}</h2>
          <p className="hy-lead">{t('matching.switchesLead')}</p>
          <table className="hy-table">
            <tbody>
              {overview.switches.map((item) => (
                <tr key={item.name} data-testid={`switch-${item.name}`}>
                  <td>{t(`matching.switch_${item.name}`)}</td>
                  <td data-testid={`switch-state-${item.name}`}>
                    {item.paused ? t('matching.paused') : t('matching.running')}
                    {item.updated_at ? (
                      <>
                        {' · '}
                        {t('matching.changed', { when: formatDate(item.updated_at, lang) })}
                      </>
                    ) : null}
                  </td>
                  <td>
                    {canSwitch ? (
                      <form action={setSwitchAction} className="hy-inline">
                        <FormContext lang={lang} back={path} />
                        <input type="hidden" name="name" value={item.name} />
                        <input type="hidden" name="paused" value={item.paused ? 'false' : 'true'} />
                        <Field label={t('matching.reason')}>
                          <input
                            className="hy-input"
                            name="reason"
                            maxLength={200}
                            data-testid={`switch-reason-${item.name}`}
                          />
                        </Field>
                        <button
                          className={item.paused ? 'hy-button' : 'hy-button secondary'}
                          type="submit"
                          data-testid={`switch-toggle-${item.name}`}>
                          {item.paused ? t('matching.resume') : t('matching.pause')}
                        </button>
                      </form>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {canSwitch ? null : (
            <p className="hy-lead" data-testid="switches-read-only">
              {t('matching.noSwitches')}
            </p>
          )}
        </section>

        <section className="hy-card">
          <h2>{t('matching.queue')}</h2>
          <table className="hy-table" data-testid="matching-queue">
            <thead>
              <tr>
                <th>{t('matching.format')}</th>
                <th>{t('matching.waiting')}</th>
                <th>{t('matching.pausedPeople')}</th>
                <th>{t('matching.median')}</th>
                <th>{t('matching.p90')}</th>
              </tr>
            </thead>
            <tbody>
              {overview.queue.map((row) => (
                <tr key={row.format} data-testid={`queue-${row.format}`}>
                  <td>{t(`matching.${row.format}`)}</td>
                  <td>{shown(row.waiting)}</td>
                  <td>{shown(row.paused)}</td>
                  <td>{row.median_wait_hours ?? '—'}</td>
                  <td>{row.p90_wait_hours ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <div className="hy-grid">
          <section className="hy-card">
            <h2>{t('matching.introductions')}</h2>
            <Groups rows={overview.introductions_7d} t={t} testId="introductions-7d" />
          </section>
          <section className="hy-card">
            <h2>{t('matching.rooms')}</h2>
            <Rows
              testId="matching-rooms"
              rows={[
                [t('matching.partnersOpen'), shown(overview.partners_open)],
                [t('matching.partnersOnBreak'), shown(overview.partners_on_break)],
                [t('matching.circlesOpen'), shown(overview.circles.open)],
                [t('matching.circlesFull'), shown(overview.circles.full)],
                [
                  t('matching.seats'),
                  overview.circles.seats_filled === null
                    ? t('matching.hidden')
                    : `${overview.circles.seats_filled} / ${overview.circles.seats_total ?? '—'}`,
                ],
              ]}
            />
          </section>
          <section className="hy-card">
            <h2>{t('matching.ai')}</h2>
            <Ai ai={overview.ai} t={t} />
          </section>
        </div>
      </Page>
    );
  },
);

function Ai({ ai, t }: { ai: MatchingOverview['ai']; t: Translate }) {
  const budget = (used: number | null, limit: number) =>
    used === null ? '—' : `${used} / ${limit}${used >= limit * 0.8 ? ' · ' + t('matching.warning') : ''}`;
  const count = (value: number | null) => (value === null ? '—' : String(value));
  return (
    <>
      <Rows
        testId="matching-ai"
        rows={[
          [t('matching.provider'), `${ai.provider}${ai.paused ? ` · ${t('matching.paused')}` : ''}`],
          [t('matching.calls'), budget(ai.calls_today, ai.daily_cap)],
          [t('matching.questions'), budget(ai.questions_today, ai.questions_cap)],
          [t('matching.pages'), budget(ai.pages_today, ai.pages_cap)],
          [t('matching.errors'), count(ai.errors_today)],
          [t('matching.tokensIn'), count(ai.tokens_in_today)],
          [t('matching.tokensOut'), count(ai.tokens_out_today)],
        ]}
      />
      <h3>{t('matching.jobs')}</h3>
      <Groups rows={ai.by_state} t={t} testId="ai-jobs" />
    </>
  );
}

function Groups({
  rows,
  t,
  testId,
}: {
  rows: { key: string; count: number | null }[];
  t: Translate;
  testId: string;
}) {
  if (!rows.length)
    return (
      <p className="hy-lead" data-testid={testId}>
        {t('matching.none')}
      </p>
    );
  return (
    <Rows
      mono
      testId={testId}
      rows={rows.map((row) => [row.key, row.count === null ? t('matching.hidden') : String(row.count)])}
    />
  );
}

function Rows({ rows, testId, mono = false }: { rows: [string, string][]; testId: string; mono?: boolean }) {
  return (
    <table className="hy-table" data-testid={testId}>
      <tbody>
        {rows.map(([label, value]) => (
          <tr key={label}>
            <td className={mono ? 'hy-mono' : undefined}>{label}</td>
            <td>{value}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
