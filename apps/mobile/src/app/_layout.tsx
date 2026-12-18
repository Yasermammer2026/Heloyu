import { reloadAppAsync } from 'expo';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';

import { AppProviders } from '@/providers/app-providers';
import { i18n, syncLayoutDirection } from '@/providers/i18n';

export default function RootLayout() {
  useEffect(() => {
    // Device language or stored choice may disagree with the native direction (e.g. first launch in Arabic).
    if (syncLayoutDirection(i18n.language)) void reloadAppAsync('Layout direction changed');
  }, []);

  return (
    <AppProviders>
      <StatusBar style="dark" />
      <Stack screenOptions={{ headerShown: false }} />
    </AppProviders>
  );
}
