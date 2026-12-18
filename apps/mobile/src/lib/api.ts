import { createApiClient } from '@heloyu/api-client';

import { env } from './env';

export const api = createApiClient({ baseUrl: env.apiUrl });
