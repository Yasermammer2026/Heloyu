/**
 * Development-only tools (design showcase) are available only in development builds. Production
 * bundles also drop their code entirely (see metro.config.js), so this is the second of two guards.
 */
export function devToolsEnabled(): boolean {
  return __DEV__;
}
