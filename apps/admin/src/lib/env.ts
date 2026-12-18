import 'server-only';

export const env = {
  /** Server-side base URL of the Heloyu API. */
  apiUrl: process.env.API_URL ?? 'http://localhost:8000',
} as const;
