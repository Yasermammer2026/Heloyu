import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // Workspace packages ship TypeScript source.
  transpilePackages: ['@heloyu/api-client', '@heloyu/design-tokens', '@heloyu/localization'],
};

export default nextConfig;
