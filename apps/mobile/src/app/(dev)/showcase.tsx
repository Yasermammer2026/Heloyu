import { Redirect } from 'expo-router';

import ShowcaseScreen from '@/dev/showcase-screen';
import { devToolsEnabled } from '@/lib/dev-tools';

/** Design-system showcase (development builds only). In production the screen module is empty. */
export default function ShowcaseRoute() {
  if (!devToolsEnabled() || !ShowcaseScreen) return <Redirect href="/" />;
  return <ShowcaseScreen />;
}
