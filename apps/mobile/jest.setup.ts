import { configure } from '@testing-library/react-native';

// expo-sqlite's key-value store needs the native module, which Jest doesn't have.
jest.mock('expo-sqlite/kv-store', () => {
  const values = new Map<string, string>();
  return {
    __esModule: true,
    default: {
      getItemSync: (key: string) => values.get(key) ?? null,
      setItemSync: (key: string, value: string) => void values.set(key, value),
      removeItemSync: (key: string) => values.delete(key),
      getAllKeysSync: () => [...values.keys()],
    },
  };
});

// Changing layout direction reloads the app natively; tests assert the call instead.
jest.mock('expo', () => ({
  ...jest.requireActual<object>('expo'),
  reloadAppAsync: jest.fn(() => Promise.resolve()),
}));

// Unit tests never reach a real server: any unmocked request fails loudly.
globalThis.fetch = jest.fn((input: unknown) =>
  Promise.reject(new Error(`Real network access is disabled in unit tests (${String(input)}); mock it.`)),
) as unknown as typeof fetch;

// Native modules without a Jest implementation: use the libraries' official mocks.
jest.mock('@react-native-community/netinfo', () =>
  jest.requireActual('@react-native-community/netinfo/jest/netinfo-mock.js'),
);
jest.mock(
  'react-native-safe-area-context',
  () => jest.requireActual('react-native-safe-area-context/jest/mock').default,
);

// Spies and replaced properties (e.g. RTL layout) never leak into the next test.
afterEach(() => {
  jest.restoreAllMocks();
});

// `make check` runs every suite in parallel, so a cold first render can take longer than RNTL's 1 s
// default. Waiting longer changes no assertion; it only stops load from failing correct tests.
configure({ asyncUtilTimeout: 5000 });
