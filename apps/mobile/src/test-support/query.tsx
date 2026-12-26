import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';

/**
 * A fresh query client per render, cleared after each test. Some queries set their own short gcTime
 * (other people's photos leave memory after five minutes); clearing removes those timers so Jest exits.
 */
const clients: QueryClient[] = [];

export function queryWrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  clients.push(client);
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

afterEach(() => {
  for (const client of clients.splice(0)) client.clear();
});
