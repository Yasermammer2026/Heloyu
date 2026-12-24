import { randomUUID } from 'node:crypto';

import { expect, test, type Locator, type Page } from '@playwright/test';

import {
  enterCode,
  firstSignIn,
  mailedCode,
  seedReport,
  staffEmail,
  submitPassword,
  type Role,
} from './support/staff';

/**
 * Staff administration (Phase 3.8) through the real admin app, test API, test GoTrue and test Mailpit: first
 * sign-in with an e-mailed password code and mandatory TOTP, the approved RBAC matrix, moderation, catalogue
 * and staff management, English and Arabic. Every test creates its own staff members.
 */

// Each test runs the real staff CLI, reads Mailpit and may wait up to one 30-second TOTP step for a fresh code
// (the API refuses a code used before), so the default 30-second budget is too small.
test.describe.configure({ timeout: 120_000 });

const NAV: Record<Role, string[]> = {
  support: ['Overview', 'Matching', 'Accounts', 'Support'],
  moderator: ['Overview', 'Matching', 'Accounts', 'Reports and cases', 'Appeals'],
  operations: ['Overview', 'Matching', 'Languages', 'Universities'],
  administrator: [
    'Overview',
    'Matching',
    'Accounts',
    'Reports and cases',
    'Appeals',
    'Support',
    'Languages',
    'Universities',
    'Staff',
    'Audit log',
  ],
};

const ALL_SECTIONS = [
  'matching',
  'accounts',
  'cases',
  'appeals',
  'support',
  'languages',
  'universities',
  'staff',
  'audit',
];
const SECTION_OF: Record<string, string> = {
  matching: 'Matching',
  accounts: 'Accounts',
  cases: 'Reports and cases',
  appeals: 'Appeals',
  support: 'Support',
  languages: 'Languages',
  universities: 'Universities',
  staff: 'Staff',
  audit: 'Audit log',
};

/**
 * Click a form's button and wait for its server action to answer. The "Done" notice alone can't prove this:
 * after one action it is already on the page, so the next action's notice check would pass before it ran.
 */
async function submit(page: Page, button: Locator) {
  const answered = page.waitForResponse((response) => response.request().method() === 'POST');
  await button.click();
  await answered;
}

async function expectDone(page: Page) {
  await expect(page.getByTestId('notice-done')).toBeVisible();
  await expect(page.getByTestId('notice-error')).toHaveCount(0);
}

test.describe('staff sign-in', () => {
  test('a signed-out visitor is sent to sign-in, and the TOTP step needs the password step first', async ({
    page,
  }) => {
    await page.goto('/en/dashboard');
    await expect(page).toHaveURL(/\/en\/sign-in$/);
    await page.goto('/en/sign-in/totp');
    await expect(page).toHaveURL(/\/en\/sign-in\?error=session_expired/);
    await expect(page.getByTestId('notice-error')).toHaveText('Your session ended. Sign in again.');
  });

  test('wrong passwords and unknown addresses get the same answer', async ({ page }) => {
    await submitPassword(page, 'en', staffEmail('nobody'), 'not the password 1');
    await expect(page.getByTestId('notice-error')).toHaveText('E-mail or password is incorrect.');
  });

  test('Arabic: right-to-left, Arabic copy, Arabic errors and a wrong TOTP code refused', async ({
    page,
  }) => {
    await page.goto('/ar/sign-in');
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('دخول الموظفين');
    await submitPassword(page, 'ar', staffEmail('nobody'), 'not the password 1');
    await expect(page.getByTestId('notice-error')).toHaveText('البريد أو كلمة المرور غير صحيحة.');

    const staff = await firstSignIn(page, 'support', 'ar');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('نظرة عامة');
    await expect(page.getByTestId('staff-role')).toHaveText('الدعم');
    await page.getByTestId('sign-out').click();
    await expect(page).toHaveURL(/\/ar\/sign-in$/);

    await submitPassword(page, 'ar', staff.email);
    await expect(page).toHaveURL(/\/ar\/sign-in\/totp$/);
    await page.getByTestId('totp-code').fill('000000');
    await page.getByTestId('totp-code').press('Enter');
    await expect(page.getByTestId('notice-error')).toHaveText('الرمز غير صحيح أو انتهت صلاحيته.');
    await enterCode(page, staff);
    await expect(page).toHaveURL(/\/ar\/dashboard$/);
  });
});

test.describe('administrator', () => {
  test('first sign-in, every section, adds a moderator, sees it audited, signs out', async ({
    page,
    context,
  }) => {
    await firstSignIn(page, 'administrator');
    await expect(page.locator('nav.hy-nav > a')).toHaveText(NAV.administrator);
    await expect(page.getByTestId('stat-open-cases')).toBeVisible();

    const cookies = await context.cookies();
    for (const name of ['hy_admin_at', 'hy_admin_rt']) {
      const cookie = cookies.find((item) => item.name === name);
      expect(cookie, name).toBeDefined();
      expect(cookie!.httpOnly).toBe(true);
      expect(cookie!.sameSite).toBe('Strict');
    }
    expect(cookies.find((item) => item.name === 'hy_admin_pending')).toBeUndefined();

    for (const section of ALL_SECTIONS) {
      await page.goto(`/en/${section}`);
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      await expect(page.getByTestId('notice-error')).toHaveCount(0);
    }

    const email = staffEmail('moderator');
    await page.goto('/en/staff');
    const form = page.getByTestId('add-staff');
    await form.locator('input[name="display_name"]').fill('New moderator');
    await form.locator('input[name="email"]').fill(email);
    await form.locator('select[name="role"]').selectOption('moderator');
    await form.locator('button[type="submit"]').click();
    await expectDone(page);
    await expect(page.getByTestId(`staff-${email}`)).toContainText('Moderator');
    expect(await mailedCode(email)).toMatch(/^\d{6}$/);

    await form.locator('input[name="display_name"]').fill('Again');
    await form.locator('input[name="email"]').fill(email);
    await form.locator('button[type="submit"]').click();
    await expect(page.getByTestId('notice-error')).toHaveText('This address already has a staff account.');

    await page.getByTestId(`staff-toggle-${email}`).click();
    await expectDone(page);
    await expect(page.getByTestId(`staff-${email}`)).toContainText('Disabled');

    await page.goto('/en/audit?action=staff.');
    await expect(page.getByTestId('audit')).toContainText('staff.created');
    await expect(page.getByTestId('audit')).toContainText('staff.updated');

    await page.getByTestId('sign-out').click();
    await expect(page).toHaveURL(/\/en\/sign-in$/);
    expect((await context.cookies()).filter((item) => item.name.startsWith('hy_admin'))).toEqual([]);
    await page.goto('/en/dashboard');
    await expect(page).toHaveURL(/\/en\/sign-in$/);
  });
});

test.describe('the approved role matrix', () => {
  for (const role of ['support', 'moderator', 'operations'] as const) {
    test(`${role} sees only its sections and is refused the others`, async ({ page }) => {
      await firstSignIn(page, role);
      await expect(page.locator('nav.hy-nav > a')).toHaveText(NAV[role]);
      for (const section of ALL_SECTIONS) {
        await page.goto(`/en/${section}`);
        if (NAV[role].includes(SECTION_OF[section]!)) {
          await expect(page.getByTestId('notice-error'), section).toHaveCount(0);
        } else {
          await expect(page.getByTestId('notice-error'), section).toHaveText('Your role doesn’t allow this.');
        }
      }
    });
  }
});

test.describe('moderation and catalogue', () => {
  test('a moderator reviews a report, restricts the account from the case and lifts it', async ({ page }) => {
    const { subject_id } = seedReport('threats', 'E2E: said they would find me');
    await firstSignIn(page, 'moderator');

    await page.goto(`/en/accounts?q=${subject_id}`);
    await expect(page.getByTestId('account-status')).toHaveText('Active');

    await page.goto('/en/cases');
    const row = page.getByTestId('cases').locator('tr', { hasText: 'Urgent' }).first();
    await row.getByRole('link').click();
    await expect(page.getByTestId('case-subject')).toHaveText(subject_id);
    await expect(page.getByTestId('case-reports')).toContainText('E2E: said they would find me');
    await expect(page.getByTestId('case-reports')).toContainText('Threats or violence');

    await page.getByTestId('move-to').selectOption('in_review');
    await page.getByTestId('move').click();
    await expectDone(page);
    await expect(page.getByRole('heading', { level: 1 })).toContainText('In review');

    const restrict = page.getByTestId('restrict-form');
    await restrict.locator('select[name="reason"]').selectOption('threats');
    await restrict.locator('textarea[name="message"]').fill('Threats aren’t allowed.');
    await restrict.locator('input[name="days"]').fill('7');
    await page.getByTestId('restrict').click();
    await expectDone(page);
    await expect(page.getByTestId('restrict-form')).toHaveCount(0);

    await page.getByTestId('case-subject').click();
    await expect(page.getByTestId('account-status')).toHaveText('Restricted');
    await expect(page.getByTestId('account-restriction')).toContainText('Threats or violence');
    await page.getByTestId('lift').click();
    await expectDone(page);
    await expect(page.getByTestId('account-status')).toHaveText('Active');
  });

  test('operations add a university with an invite link, revoke it and pause the university', async ({
    page,
  }) => {
    await firstSignIn(page, 'operations');
    const short = `E2E${randomUUID().slice(0, 6)}`;
    await page.goto('/en/universities');
    const form = page.getByTestId('add-university');
    await form.locator('input[name="name"]').fill(`University of ${short}`);
    await form.locator('input[name="short_name"]').fill(short);
    await form.locator('input[name="country"]').fill('IE');
    await form.locator('input[name="domains"]').fill(`${short.toLowerCase()}.example.ie`);
    await form.locator('button[type="submit"]').click();
    await expectDone(page);

    const card = page.getByTestId(`university-${short}`);
    await expect(card).toContainText(`${short.toLowerCase()}.example.ie`);
    await card.locator('input[name="label"]').fill('Welcome week');
    await submit(page, card.getByRole('button', { name: 'New invite link' }));
    await expectDone(page);
    await expect(card).toContainText('Welcome week');
    await submit(page, card.getByRole('button', { name: 'Revoke' }));
    await expectDone(page);
    await expect(card).toContainText('Revoked');
    await submit(page, card.getByRole('button', { name: 'Pause' }));
    await expectDone(page);
    await expect(card).toContainText('Paused');

    await page.goto('/en/universities');
    await form.locator('input[name="name"]').fill('Another');
    await form.locator('input[name="short_name"]').fill(`${short}b`);
    await form.locator('input[name="country"]').fill('IE');
    await form.locator('input[name="domains"]').fill(`${short.toLowerCase()}.example.ie`);
    await form.locator('button[type="submit"]').click();
    await expect(page.getByTestId('notice-error')).toHaveText(
      'Another university already uses one of these domains.',
    );
  });
});

test.describe('matching overview and pause switches (Phase 4)', () => {
  test('an administrator pauses AI help with a reason, sees it audited, and resumes it', async ({ page }) => {
    await firstSignIn(page, 'administrator');
    await page.goto('/en/matching');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Matching');
    await expect(page.getByTestId('matching-setting')).toHaveText('On');
    await expect(page.getByTestId('queue-partner')).toBeVisible();
    await expect(page.getByTestId('queue-circle')).toBeVisible();
    await expect(page.getByTestId('matching-ai')).toContainText('fake');
    await expect(page.getByTestId('matching-ai')).toContainText('Question requests');
    await expect(page.getByTestId('matching-ai')).toContainText('Profile requests');

    const reason = `E2E check ${randomUUID().slice(0, 6)}`;
    await expect(page.getByTestId('switch-state-ai_profile')).toContainText('Running');
    await page.getByTestId('switch-reason-ai_profile').fill(reason);
    await submit(page, page.getByTestId('switch-toggle-ai_profile'));
    await expectDone(page);
    await expect(page.getByTestId('switch-state-ai_profile')).toContainText('Paused');
    await expect(page.getByTestId('switch-state-matching')).toContainText('Running');

    await submit(page, page.getByTestId('switch-toggle-ai_profile'));
    await expectDone(page);
    await expect(page.getByTestId('switch-state-ai_profile')).toContainText('Running');

    await page.goto('/en/audit?action=switch.');
    await expect(page.getByTestId('audit')).toContainText('switch.changed');
    await expect(page.getByTestId('audit')).toContainText(reason);
  });

  test('support sees the aggregates but no switch; Arabic is right-to-left', async ({ page }) => {
    await firstSignIn(page, 'support');
    await page.goto('/en/matching');
    await expect(page.getByTestId('matching-queue')).toBeVisible();
    await expect(page.getByTestId('switches-read-only')).toBeVisible();
    await expect(page.getByTestId('switch-toggle-matching')).toHaveCount(0);
    await expect(page.getByTestId('switch-toggle-ai_profile')).toHaveCount(0);

    await page.goto('/ar/matching');
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('المطابقة');
    await expect(page.getByTestId('switches-read-only')).toHaveText(
      'لا يغيّر هذه إلا فريق العمليات والمسؤولون.',
    );
  });
});
