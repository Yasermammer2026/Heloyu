import { ApiError } from '@heloyu/api-client';

import { i18n } from '@/providers/i18n';

import { errorMessage, fieldErrors } from '../errors';

const t = i18n.t.bind(i18n);

afterEach(async () => {
  await i18n.changeLanguage('en');
});

test('API codes become translated sentences, never the server text', () => {
  expect(errorMessage(new ApiError(401, 'invalid_credentials', 'raw'), t)).toBe(
    'Email or password is incorrect.',
  );
  expect(errorMessage(new ApiError(429, 'rate_limited', 'raw'), t)).toBe(
    'Too many tries. Wait a little and try again.',
  );
  expect(errorMessage(new ApiError(0, 'network_error', 'raw'), t)).toBe(
    'You’re offline. Check your connection.',
  );
  expect(errorMessage(new ApiError(0, 'timeout', 'raw'), t)).toBe('That took too long. Try again.');
  expect(errorMessage(new ApiError(500, 'internal_error', 'Traceback…'), t)).toBe(
    'Something went wrong. Try again.',
  );
  expect(errorMessage(new Error('boom'), t)).toBe('Something went wrong. Try again.');
});

test('errors are translated to Arabic', async () => {
  await i18n.changeLanguage('ar');
  expect(errorMessage(new ApiError(400, 'invalid_code', 'raw'), t)).toBe('هذا الرمز غير صحيح.');
});

test('field errors use known reasons, otherwise a neutral "check this"', () => {
  const error = new ApiError(422, 'validation_failed', 'raw', {
    fields: { date_of_birth: ['under_minimum_age'], password: ['weak'], email: ['value_error'] },
  });
  expect(fieldErrors(error, t)).toEqual({
    date_of_birth: 'You must be 18 or older.',
    password: 'Choose a stronger password.',
    email: 'Check this.',
  });
  expect(fieldErrors(new Error('x'), t)).toEqual({});
});
