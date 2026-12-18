const original = process.env.EXPO_PUBLIC_API_URL;
afterEach(() => {
  if (original === undefined) delete process.env.EXPO_PUBLIC_API_URL;
  else process.env.EXPO_PUBLIC_API_URL = original;
});

function loadEnv() {
  let env!: typeof import('../env').env;
  jest.isolateModules(() => {
    env = jest.requireActual<typeof import('../env')>('../env').env;
  });
  return env;
}

test('uses EXPO_PUBLIC_API_URL when set', () => {
  process.env.EXPO_PUBLIC_API_URL = 'http://localhost:18000';
  expect(loadEnv().apiUrl).toBe('http://localhost:18000');
});

test('falls back to the default local API', () => {
  delete process.env.EXPO_PUBLIC_API_URL;
  expect(loadEnv().apiUrl).toBe('http://localhost:8000');
});
