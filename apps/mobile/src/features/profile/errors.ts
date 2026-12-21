import { ApiError } from '@heloyu/api-client';
import type { TFunction } from 'i18next';

import { errorMessage } from '@/features/auth/public';

/** A sentence for a failed profile or settings save. */
export function profileError(error: unknown, t: TFunction): string {
  if (error instanceof ApiError) {
    if (error.code === 'campus_needs_membership') return t('profile.errors.campus_needs_membership');
    if (error.fields.home_country) return t('profile.errors.home_country');
    if (error.code === 'validation_failed') return t('profile.errors.save');
  }
  return errorMessage(error, t);
}
