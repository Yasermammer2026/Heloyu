import { Page } from '@/components/ui';
import { staffPage } from '@/lib/staff-page';

export default staffPage(
  'overview',
  () => '/dashboard',
  async ({ t, api }) => {
    const stats = await api.stats();
    const tiles: [string, number, string][] = [
      ['dashboard.openCases', stats.open_cases, 'stat-open-cases'],
      ['dashboard.urgentCases', stats.urgent_cases, 'stat-urgent'],
      ['dashboard.appeals', stats.appeals_waiting, 'stat-appeals'],
      ['dashboard.support', stats.support_open, 'stat-support'],
      ['dashboard.universities', stats.universities_active, 'stat-universities'],
      ['dashboard.memberships', stats.memberships_active, 'stat-memberships'],
    ];
    return (
      <Page title={t('dashboard.title')}>
        <div className="hy-grid">
          {tiles.map(([label, value, id]) => (
            <div className="hy-card hy-stat" key={id}>
              <span>{t(label)}</span>
              <strong data-testid={id}>{value}</strong>
            </div>
          ))}
        </div>
        <div className="hy-grid">
          <section className="hy-card">
            <h2>{t('dashboard.accounts')}</h2>
            <Counts rows={stats.accounts} label={(key) => t(`values.${key}`)} none={t('dashboard.none')} />
          </section>
          <section className="hy-card">
            <h2>{t('dashboard.waitlist')}</h2>
            <Counts rows={stats.waitlist} label={(key) => key} none={t('dashboard.none')} />
          </section>
        </div>
      </Page>
    );
  },
);

function Counts({
  rows,
  label,
  none,
}: {
  rows: { key: string; count: number }[];
  label: (key: string) => string;
  none: string;
}) {
  if (!rows.length) return <p className="hy-lead">{none}</p>;
  return (
    <table className="hy-table">
      <tbody>
        {rows.map((row) => (
          <tr key={row.key}>
            <td>{label(row.key)}</td>
            <td>{row.count}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
