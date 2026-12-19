// metro.config.js is CommonJS run by Node at bundle time.
const { createResolveRequest, DEV_ONLY_DIR } = jest.requireActual<{
  createResolveRequest: (
    isProduction: () => boolean,
    upstream?: Resolver,
  ) => (context: { resolveRequest: Resolver }, moduleName: string, platform: string | null) => unknown;
  DEV_ONLY_DIR: string;
}>('../../metro.config.js');

type Resolver = (context: unknown, moduleName: string, platform: string | null) => unknown;

const devFile = { type: 'sourceFile', filePath: `${DEV_ONLY_DIR}showcase-screen.tsx` };
// A sibling directory whose name starts the same way must not match.
const appFile = {
  type: 'sourceFile',
  filePath: DEV_ONLY_DIR.replace(/dev([\\/])$/, 'developer$1button.tsx'),
};
const asset = { type: 'assetFiles', filePaths: [`${DEV_ONLY_DIR}logo.png`] };

test('the dev-only directory is apps/mobile/src/dev', () => {
  expect(DEV_ONLY_DIR).toMatch(/[\\/]apps[\\/]mobile[\\/]src[\\/]dev[\\/]$/);
  expect(appFile.filePath).toMatch(/[\\/]src[\\/]developer[\\/]button\.tsx$/);
});

test('production bundles replace dev-only modules with an empty module', () => {
  const resolve = createResolveRequest(
    () => true,
    () => devFile,
  );
  expect(resolve({ resolveRequest: jest.fn() }, '@/dev/showcase-screen', 'android')).toEqual({
    type: 'empty',
  });
});

test('production bundles keep every other module', () => {
  const resolve = createResolveRequest(
    () => true,
    () => appFile,
  );
  expect(resolve({ resolveRequest: jest.fn() }, '@/ui/button', 'android')).toBe(appFile);
  const assets = createResolveRequest(
    () => true,
    () => asset,
  );
  expect(assets({ resolveRequest: jest.fn() }, './logo.png', 'android')).toBe(asset);
});

test('development bundles keep dev-only modules', () => {
  const resolve = createResolveRequest(
    () => false,
    () => devFile,
  );
  expect(resolve({ resolveRequest: jest.fn() }, '@/dev/showcase-screen', 'android')).toBe(devFile);
});

test('without a custom upstream resolver, Metro’s own resolver is used', () => {
  const resolveRequest = jest.fn(() => devFile);
  const resolve = createResolveRequest(() => true);
  expect(resolve({ resolveRequest }, '@/dev/showcase-screen', 'ios')).toEqual({ type: 'empty' });
  expect(resolveRequest).toHaveBeenCalledWith({ resolveRequest }, '@/dev/showcase-screen', 'ios');
});
