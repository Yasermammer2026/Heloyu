import { createApiClient } from '@heloyu/api-client';

import { tokenSource } from '@/features/auth/session';

import { env } from './env';

/** The app's API client: authenticated calls refresh an expired token once, then retry. */
export const api = createApiClient({ baseUrl: env.apiUrl, tokens: tokenSource });
