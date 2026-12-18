import { expect, test, type Page } from '@playwright/test';

import { adminWithApiDownUrl } from '../playwright.config';

/**
 * The API status streams in after the page shell. While React swaps it in, the DOM briefly holds both the
 * "checking" fallback and the result, so assert on the visible one, then that the fallback is gone.
 */
async function expectApiStatus(page: Page, text: string) {
  await expect(page.getByTestId('api-status').filter({ visible: true })).toHaveText(text);
  await expect(page.getByTestId('api-status')).toHaveCount(1);
}

test.describe('language routing', () => {
  test('/ redirects an English browser to /en', async ({ browser }) => {
    const context = await browser.newContext({ locale: 'en-IE' });
    const page = await context.newPage();
    await page.goto('/');
    await expect(page).toHaveURL(/\/en$/);
    await context.close();
  });

  test('/ redirects an Arabic browser to /ar', async ({ browser }) => {
    const context = await browser.newContext({ locale: 'ar-EG' });
    const page = await context.newPage();
    await page.goto('/');
    await expect(page).toHaveURL(/\/ar$/);
    await context.close();
  });

  test('an unsupported browser language falls back to English', async ({ browser }) => {
    const context = await browser.newContext({ locale: 'de-DE' });
    const page = await context.newPage();
    await page.goto('/');
    await expect(page).toHaveURL(/\/en$/);
    await context.close();
  });

  test('an unsupported language path is not served', async ({ page }) => {
    const response = await page.goto('/fr');
    await expect(page).toHaveURL(/\/en\/fr$/);
    expect(response?.status()).toBe(404);
  });
});

test.describe('English (LTR)', () => {
  test('renders left-to-right English with a healthy API', async ({ page }) => {
    await page.goto('/en');
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    await expect(page.locator('html')).toHaveAttribute('dir', 'ltr');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('heloyu admin');
    await expect(page.getByText('Show more. Say less.')).toBeVisible();
    await expectApiStatus(page, 'API: ok');
  });

  test('uses Design V3 tokens', async ({ page }) => {
    await page.goto('/en');
    // V3: Tangerine is "you", Paper is the background.
    await expect(page.getByRole('heading', { level: 1 })).toHaveCSS('color', 'rgb(255, 106, 61)');
    await expect(page.locator('body')).toHaveCSS('background-color', 'rgb(255, 247, 236)');
  });

  test('is not indexed by search engines', async ({ page }) => {
    await page.goto('/en');
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', 'noindex, nofollow');
  });
});

test.describe('Arabic (RTL)', () => {
  test('renders right-to-left Arabic with a healthy API', async ({ page }) => {
    await page.goto('/ar');
    await expect(page.locator('html')).toHaveAttribute('lang', 'ar');
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
    await expect(page.getByText('أظهِر أكثر. قُل أقل.')).toBeVisible();
    await expectApiStatus(page, 'الخادم: يعمل');
  });

  test('switching the path between languages flips the direction', async ({ page }) => {
    await page.goto('/en');
    await expect(page.locator('html')).toHaveAttribute('dir', 'ltr');
    await page.goto('/ar');
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
    await page.goto('/en');
    await expect(page.locator('html')).toHaveAttribute('dir', 'ltr');
  });
});

test.describe('API unavailable', () => {
  test('English page reports the API as unreachable', async ({ page }) => {
    await page.goto(`${adminWithApiDownUrl}/en`);
    await expectApiStatus(page, 'API: unreachable');
  });

  test('Arabic page reports the API as unreachable', async ({ page }) => {
    await page.goto(`${adminWithApiDownUrl}/ar`);
    await expectApiStatus(page, 'الخادم: غير متاح');
  });
});
