import { Redirect, Stack } from 'expo-router';

import { useSession } from '@/features/auth';

/** Signed-out screens. Once signed in, the entry gate decides where to go. */
export default function AuthLayout() {
  const phase = useSession((state) => state.phase);
  if (phase === 'signedIn') return <Redirect href="/" />;
  return <Stack screenOptions={{ headerShown: false }} />;
}
