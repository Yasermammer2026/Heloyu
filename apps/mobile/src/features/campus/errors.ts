import { ApiError } from '@heloyu/api-client';
import type { TFunction } from 'i18next';

import { errorMessage } from '@/features/auth/public';

const campusCodes = new Set([
  'unknown_university',
  'email_in_use',
  'invalid_code',
  'code_expired',
  'university_unavailable',
  'invite_expired',
  'invite_not_found',
]);

export function campusError(error: unknown, t: TFunction): string {
  if (error instanceof ApiError) {
    if (campusCodes.has(error.code)) return t(`campus.errors.${error.code}`);
    if (error.fields.email?.includes('invalid')) return t('campus.errors.invalid');
  }
  return errorMessage(error, t);
}
