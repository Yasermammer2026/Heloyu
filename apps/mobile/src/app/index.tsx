import { Redirect } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { restoreSession, useSession } from '@/features/auth';
import { Screen, ScreenState } from '@/ui';

/** The entry gate: sends people to the welcome screen, the eligibility check or the app. */
export default function EntryGate() {
  const { t } = useTranslation();
  const phase = useSession((state) => state.phase);
  const status = useSession((state) => state.account?.status);

  if (phase === 'loading') {
    return (
      <Screen scroll={false} offlineBanner={false}>
        <ScreenState kind="loading" />
      </Screen>
    );
  }
  if (phase === 'offline') {
    return (
      <Screen scroll={false} offlineBanner={false}>
        <ScreenState
          kind="offline"
          onRetry={() => void restoreSession()}
          title={t('ui.state.offlineTitle')}
        />
      </Screen>
    );
  }
  if (phase === 'signedOut') return <Redirect href="/welcome" />;
  if (status === 'pending_eligibility') return <Redirect href="/eligibility" />;
  return <Redirect href="/home" />;
}
