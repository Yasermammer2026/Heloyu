import type { Account, Session } from '@heloyu/api-client';

/** In-memory stand-ins for the native keystore and random bytes, shared by the auth tests. */
export const mockStore = new Map<string, string>();

jest.mock('expo-secure-store', () => ({
  AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY: 'afterFirstUnlockThisDeviceOnly',
  getItemAsync: jest.fn(async (key: string) => mockStore.get(key) ?? null),
  setItemAsync: jest.fn(async (key: string, value: string) => void mockStore.set(key, value)),
  deleteItemAsync: jest.fn(async (key: string) => void mockStore.delete(key)),
}));

/** The parts of Node's crypto the fakes use (typed here: the app has no Node types). */
type NodeCrypto = {
  createHash: (algorithm: 'sha256') => {
    update: (data: Uint8Array | string) => { digest: { (): Uint8Array; (encoding: 'base64url'): string } };
  };
  randomBytes: (length: number) => Uint8Array;
};

/** SHA-256 as base64url, to check PKCE challenges independently of the app's code. */
export function sha256Base64Url(text: string): string {
  return jest.requireActual<NodeCrypto>('crypto').createHash('sha256').update(text).digest('base64url');
}

jest.mock('expo-crypto', () => {
  const { createHash, randomBytes } = jest.requireActual<NodeCrypto>('crypto');
  return {
    CryptoDigestAlgorithm: { SHA256: 'SHA-256' },
    getRandomBytes: (length: number) => new Uint8Array(randomBytes(length)),
    digest: async (_: string, data: Uint8Array) => {
      const hash = createHash('sha256').update(data).digest();
      return hash.buffer.slice(hash.byteOffset, hash.byteOffset + hash.byteLength);
    },
  };
});

jest.mock('expo-web-browser', () => ({ openAuthSessionAsync: jest.fn() }));

beforeEach(() => mockStore.clear());

export function account(overrides: Partial<Account> = {}): Account {
  return {
    id: '00000000-0000-4000-8000-000000000001',
    email: 'ada@example.com',
    status: 'onboarding',
    language: 'en',
    created_at: '2026-12-19T09:00:00Z',
    ...overrides,
  };
}

export function session(overrides: Partial<Session> = {}, accountOverrides: Partial<Account> = {}): Session {
  return {
    access_token: 'access-1',
    refresh_token: 'refresh-1',
    token_type: 'bearer',
    expires_in: 900,
    account: account(accountOverrides),
    ...overrides,
  };
}
