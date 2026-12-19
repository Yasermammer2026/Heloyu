import { Redirect } from 'expo-router';

import FoundationScreen from '@/dev/foundation-screen';
import { devToolsEnabled } from '@/lib/dev-tools';

/** Toolchain check (development builds only). In production the screen module is empty. */
export default function FoundationRoute() {
  if (!devToolsEnabled() || !FoundationScreen) return <Redirect href="/" />;
  return <FoundationScreen />;
}
