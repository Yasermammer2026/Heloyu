import { Redirect } from 'expo-router';

import { PeopleStateScreen } from '@/dev/people-states-screen';
import { devToolsEnabled } from '@/lib/dev-tools';

/** The Phase 4 state gallery (development builds only). In production the screen module is empty. */
export default function Route() {
  if (!devToolsEnabled() || !PeopleStateScreen) return <Redirect href="/" />;
  return <PeopleStateScreen />;
}
