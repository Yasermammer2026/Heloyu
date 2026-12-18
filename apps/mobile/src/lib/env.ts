/** Public runtime config. EXPO_PUBLIC_* values are inlined at bundle time — never put secrets here. */
export const env = {
  apiUrl: process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000',
} as const;
