import { defineConfig, devices } from '@playwright/test';

/**
 * Admin end-to-end tests. Run with `make test-admin`, which starts the isolated test API first.
 * Two production servers from one `next build`: one wired to the test API, one to an unreachable API.
 */
const port = Number(process.env.TEST_ADMIN_PORT ?? 3101);
const downPort = Number(process.env.TEST_ADMIN_DOWN_PORT ?? 3102);
const apiUrl = process.env.TEST_API_URL ?? `http://127.0.0.1:${process.env.TEST_API_PORT ?? 18000}`;
// Servers listen on IPv6 loopback: with WSL mirrored networking a closed IPv4 loopback port hangs instead of
// refusing, which stalls Playwright's port check and makes "API down" slow and flaky. ::1 refuses at once.
const host = '[::1]';
// Nothing listens on port 9 (discard): the connection is refused, as when the API is down.
const unreachableApiUrl = `http://${host}:9`;

export const adminUrl = `http://${host}:${port}`;
export const adminWithApiDownUrl = `http://${host}:${downPort}`;

const server = (listenPort: number, api: string) => ({
  command: `pnpm exec next start --hostname ::1 --port ${listenPort}`,
  url: `http://${host}:${listenPort}/en`,
  env: { API_URL: api, NEXT_TELEMETRY_DISABLED: '1' },
  reuseExistingServer: false,
  timeout: 60_000,
});

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI
    ? [['github'], ['html', { open: 'never' }]]
    : [['list'], ['html', { open: 'never' }]],
  use: { baseURL: adminUrl, trace: 'retain-on-failure' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [server(port, apiUrl), server(downPort, unreachableApiUrl)],
});
