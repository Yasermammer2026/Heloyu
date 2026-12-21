import { Redirect, Stack, useSegments } from 'expo-router';
import { useEffect } from 'react';

import { useSession } from '@/features/auth';
import { attributePendingInvite } from '@/features/campus';
import { useApplyTextSize } from '@/features/profile';

/**
 * Signed-in screens. Each account status has its place: the age check (external sign-in), onboarding
 * (V3 pp. 4–7) until the promise is accepted, then the app. Campus (V3 p. 8) is open to both onboarding
 * and active accounts: it is offered after the promise and from the Campus choice on p. 6. A restricted
 * account sees only its restriction; one awaiting deletion only the way back.
 */
export default function AppLayout() {
  const phase = useSession((state) => state.phase);
  const status = useSession((state) => state.account?.status);
  const segments = useSegments() as string[];
  const onEligibility = segments.includes('eligibility');
  const onOnboarding = segments.includes('onboarding');
  const onCampus = segments.includes('campus');
  const eligible = phase === 'signedIn' && status !== undefined && status !== 'pending_eligibility';
  useEffect(() => {
    if (eligible) void attributePendingInvite();
  }, [eligible]);
  useApplyTextSize(phase === 'signedIn' && status === 'active');
  if (phase !== 'signedIn') return <Redirect href="/" />;
  if (status === 'pending_eligibility')
    return onEligibility ? (
      <Stack screenOptions={{ headerShown: false }} />
    ) : (
      <Redirect href="/eligibility" />
    );
  // A restricted account, or one awaiting deletion, keeps exactly one screen (SAF-03, DATA-03).
  const only = status === 'restricted' ? 'restricted' : status === 'deletion_pending' ? 'deletion' : null;
  if (only)
    return segments.includes(only) ? (
      <Stack screenOptions={{ headerShown: false }} />
    ) : (
      <Redirect href={`/${only}`} />
    );
  if (segments.includes('restricted') || segments.includes('deletion')) return <Redirect href="/" />;
  if (status === 'onboarding' && !onOnboarding && !onCampus) return <Redirect href="/onboarding" />;
  if (status !== 'onboarding' && (onOnboarding || onEligibility)) return <Redirect href="/home" />;
  return <Stack screenOptions={{ headerShown: false }} />;
}
