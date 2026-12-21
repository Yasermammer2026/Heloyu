import { ApiError } from '@heloyu/api-client';
import type { TFunction } from 'i18next';

import { errorMessage } from '@/features/auth/public';

const KNOWN = new Set(['rate_limited', 'already_appealed']);

/** Safety and privacy errors in plain words; anything else falls back to the general messages. */
export function safetyError(error: unknown, t: TFunction): string {
  if (error instanceof ApiError && KNOWN.has(error.code)) return t(`safety.errors.${error.code}`);
  if (
    error instanceof ApiError &&
    error.status >= 400 &&
    error.status < 500 &&
    error.code !== 'network_error'
  ) {
    return t('safety.errors.generic');
  }
  return errorMessage(error, t);
}
