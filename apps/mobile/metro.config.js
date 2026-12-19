// Learn more: https://docs.expo.dev/guides/customizing-metro/
const path = require('node:path');
const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);

/** Development-only screens (design showcase, previews). Never shipped in production bundles. */
const DEV_ONLY_DIR = path.join(__dirname, 'src', 'dev') + path.sep;

/**
 * In production bundles (`expo export`, release builds: NODE_ENV=production) every module under
 * src/dev resolves to an empty module, so its code is not in the shipped JavaScript at all. The routes
 * that import it also redirect home when `__DEV__` is false.
 */
function createResolveRequest(isProduction, upstream) {
  return (context, moduleName, platform) => {
    const resolve = upstream ?? context.resolveRequest;
    const resolution = resolve(context, moduleName, platform);
    if (isProduction() && resolution.type === 'sourceFile' && resolution.filePath.startsWith(DEV_ONLY_DIR)) {
      return { type: 'empty' };
    }
    return resolution;
  };
}

config.resolver.resolveRequest = createResolveRequest(
  () => process.env.NODE_ENV === 'production',
  config.resolver.resolveRequest,
);

module.exports = config;
module.exports.createResolveRequest = createResolveRequest;
module.exports.DEV_ONLY_DIR = DEV_ONLY_DIR;
