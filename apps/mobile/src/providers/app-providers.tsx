import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState, type ReactNode } from 'react';
import { I18nextProvider } from 'react-i18next';
import { GestureHandlerRootView } from 'react-native-gesture-handler';

import { watchAccountStatus } from '@/features/safety';

import { i18n } from './i18n';

/** One query client; any request refused because the account was just restricted (or its deletion
 * scheduled on another device) reloads the account, so the app moves to the screen that state allows. */
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: { queries: { retry: 1 } },
    queryCache: new QueryCache({ onError: watchAccountStatus }),
    mutationCache: new MutationCache({ onError: watchAccountStatus }),
  });
}

export function AppProviders({ children }: { children: ReactNode }) {
  const [queryClient] = useState(createQueryClient);
  return (
    <GestureHandlerRootView style={{ flex: 1 }}>
      <I18nextProvider i18n={i18n}>
        <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
      </I18nextProvider>
    </GestureHandlerRootView>
  );
}
