import { reloadAppAsync } from 'expo';
import { Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';

import { restoreSession } from '@/features/auth';
import { AppProviders } from '@/providers/app-providers';
import { i18n, syncLayoutDirection } from '@/providers/i18n';
import { useAppFonts } from '@/ui/fonts';

// Keep the splash screen up until the design-system fonts are ready, so text never re-flows.
void SplashScreen.preventAutoHideAsync();

export default function RootLayout() {
  const fontsReady = useAppFonts();

  useEffect(() => {
    // Device language or stored choice may disagree with the native direction (e.g. first launch in Arabic).
    if (syncLayoutDirection(i18n.language)) void reloadAppAsync('Layout direction changed');
  }, []);

  useEffect(() => {
    void restoreSession();
  }, []);

  useEffect(() => {
    if (fontsReady) void SplashScreen.hideAsync();
  }, [fontsReady]);

  if (!fontsReady) return null;

  return (
    <AppProviders>
      <StatusBar style="dark" />
      <Stack screenOptions={{ headerShown: false }} />
    </AppProviders>
  );
}
