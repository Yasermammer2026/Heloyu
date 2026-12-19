import { Redirect, Stack, useSegments } from 'expo-router';

import { useSession } from '@/features/auth';

/** Signed-in screens. Accounts that still need the age check stay on it. */
export default function AppLayout() {
  const phase = useSession((state) => state.phase);
  const status = useSession((state) => state.account?.status);
  const segments = useSegments();
  const onEligibility = segments.at(-1) === 'eligibility';
  if (phase !== 'signedIn') return <Redirect href="/" />;
  if (status === 'pending_eligibility' && !onEligibility) return <Redirect href="/eligibility" />;
  if (status !== 'pending_eligibility' && onEligibility) return <Redirect href="/home" />;
  return <Stack screenOptions={{ headerShown: false }} />;
}
