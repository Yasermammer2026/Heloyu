// expo-sqlite's key-value store needs the native module, which Jest doesn't have.
jest.mock('expo-sqlite/kv-store', () => {
  const values = new Map<string, string>();
  return {
    __esModule: true,
    default: {
      getItemSync: (key: string) => values.get(key) ?? null,
      setItemSync: (key: string, value: string) => void values.set(key, value),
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
