import { Redirect } from 'expo-router';

import SafetyDemoScreen from '@/dev/safety-demo-screen';
import { devToolsEnabled } from '@/lib/dev-tools';

/** Fictional people to try blocking and reporting on (development builds only). */
export default function SafetyDemoRoute() {
  if (!devToolsEnabled() || !SafetyDemoScreen) return <Redirect href="/" />;
  return <SafetyDemoScreen />;
}
