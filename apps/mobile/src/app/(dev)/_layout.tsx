import { Redirect, Stack } from 'expo-router';

import { devToolsEnabled } from '@/lib/dev-tools';

/** Development-only screens. Production builds redirect home (and ship none of their code). */
export default function DevLayout() {
  if (!devToolsEnabled()) return <Redirect href="/" />;
  return <Stack screenOptions={{ headerShown: false }} />;
}
