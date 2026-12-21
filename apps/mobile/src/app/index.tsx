import { Redirect } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { restoreSession, useSession } from '@/features/auth';
import { Screen, ScreenState } from '@/ui';

/** The entry gate: sends people to the welcome screen, the eligibility check, onboarding, the app, or the
 * one screen a restricted account or one awaiting deletion keeps. */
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
  if (status === 'onboarding') return <Redirect href="/onboarding" />;
  if (status === 'restricted') return <Redirect href="/restricted" />;
  if (status === 'deletion_pending') return <Redirect href="/deletion" />;
  return <Redirect href="/home" />;
}
