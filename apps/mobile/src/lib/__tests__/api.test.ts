import { createApiClient } from '@heloyu/api-client';

import { tokenSource } from '@/features/auth/session';

import { env } from '../env';

jest.mock('@heloyu/api-client', () => {
  const actual = jest.requireActual<typeof import('@heloyu/api-client')>('@heloyu/api-client');
  return { ...actual, createApiClient: jest.fn(actual.createApiClient) };
});

test('the app API client uses the configured API URL and the session token source', () => {
  jest.isolateModules(() => {
    jest.requireActual<typeof import('../api')>('../api');
  });
  expect(createApiClient).toHaveBeenCalledWith({ baseUrl: env.apiUrl, tokens: expect.objectContaining({}) });
  const options = jest.mocked(createApiClient).mock.calls.find(([o]) => o.tokens)?.[0];
  expect(Object.keys(options?.tokens ?? {}).sort()).toEqual(Object.keys(tokenSource).sort());
});
