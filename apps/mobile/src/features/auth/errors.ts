import { ApiError } from '@heloyu/api-client';
import type { TFunction } from 'i18next';

const known = new Set([
  'auth_unavailable',
  'rate_limited',
  'invalid_credentials',
  'email_not_verified',
  'account_restricted',
  'invalid_code',
  'code_expired',
  'verification_device_mismatch',
  'legal_version_outdated',
  'not_eligible',
  'oauth_failed',
  'provider_unavailable',
  'session_revoked',
  'registration_failed',
  'reset_failed',
]);

const fieldReasons = new Set([
  'weak',
  'same_password',
  'date_in_future',
  'date_implausible',
  'under_minimum_age',
  'required',
  'too_long',
  'hidden_characters',
]);

/** A sentence for the person, never the server's raw message (which is English-only). */
export function errorMessage(error: unknown, t: TFunction): string {
  if (!(error instanceof ApiError)) return t('auth.errors.generic');
  if (error.code === 'network_error') return t('auth.errors.network');
  if (error.code === 'timeout') return t('auth.errors.timeout');
  if (known.has(error.code)) return t(`auth.errors.${error.code}`);
  return t('auth.errors.generic');
}

/** Field errors from a 422, keyed by the API's field names, translated. */
export function fieldErrors(error: unknown, t: TFunction): Record<string, string> {
  if (!(error instanceof ApiError)) return {};
  return Object.fromEntries(
    Object.entries(error.fields).map(([field, reasons]) => {
      const reason = reasons.find((r) => fieldReasons.has(r));
      return [field, reason ? t(`auth.errors.${reason}`) : t('auth.errors.check')];
    }),
  );
}
