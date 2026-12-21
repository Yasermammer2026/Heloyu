import path from 'node:path';

import { expect, test, type Page } from '@playwright/test';

import { enterCode, firstSignIn, seedReport, submitPassword, type Staff } from './support/staff';

/**
 * Evidence only: English and Arabic screenshots of the staff admin (Phase 3.8), written to
 * ADMIN_SCREENSHOTS_DIR. Skipped unless that is set, e.g.
 * `ADMIN_SCREENSHOTS_DIR=~/heloyu-review/phase-3.8 make test-admin`. Test stack data only; the TOTP QR code
 * and key are masked.
 */
const dir = process.env.ADMIN_SCREENSHOTS_DIR;
test.skip(!dir, 'set ADMIN_SCREENSHOTS_DIR to take admin screenshots');
test.describe.configure({ timeout: 240_000 });

async function shot(page: Page, name: string) {
  await expect(page.getByRole('heading', { level: 1 }).first()).toBeVisible();
  await page.screenshot({
    path: path.join(dir!, `admin-${name}.png`),
    fullPage: true,
    mask: [page.locator('img.hy-qr'), page.getByTestId('totp-secret')],
  });
}

test('admin screens in English and Arabic', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  const { subject_id } = seedReport('harassment', 'Screenshot: repeated unwanted messages');

  await page.goto('/en/sign-in');
  await shot(page, 'sign-in-en');
  await page.goto('/ar/sign-in');
  await shot(page, 'sign-in-ar');

  const staff: Staff = await firstSignIn(page, 'administrator');
  for (const lang of ['en', 'ar'] as const) {
    await page.goto(`/${lang}/dashboard`);
    await shot(page, `dashboard-${lang}`);
    await page.goto(`/${lang}/cases`);
    await shot(page, `cases-${lang}`);
    await page.getByTestId('cases').getByRole('link').first().click();
    await expect(page.getByTestId('case-reports')).toBeVisible();
    await shot(page, `case-${lang}`);
    await page.goto(`/${lang}/accounts?q=${subject_id}`);
    await expect(page.getByTestId('account-card')).toBeVisible();
    await shot(page, `account-${lang}`);
    for (const section of ['appeals', 'support', 'languages', 'universities', 'staff', 'audit']) {
      await page.goto(`/${lang}/${section}`);
      await shot(page, `${section}-${lang}`);
    }
  }

  // The TOTP step (masked) after signing in again.
  await page.getByTestId('sign-out').click();
  await submitPassword(page, 'en', staff.email);
  await expect(page).toHaveURL(/\/en\/sign-in\/totp$/);
  await shot(page, 'totp-en');
  await enterCode(page, staff);
  await expect(page).toHaveURL(/\/en\/dashboard$/);
});
