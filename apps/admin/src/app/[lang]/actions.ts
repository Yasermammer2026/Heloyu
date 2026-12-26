'use server';

import { ApiError } from '@heloyu/api-client';
import type { CaseStatus, StaffRole, SupportStatus, TotpEnrolment } from '@heloyu/api-client/admin';
import { isSupportedLanguage, type Language } from '@heloyu/localization';
import { redirect } from 'next/navigation';

import {
  anonymousClient,
  clearSession,
  readPending,
  staffClient,
  storePending,
  storeSession,
} from '@/lib/session';

/** Every mutation is a server action: tokens stay on the server, forms work without client JavaScript. */

function text(form: FormData, name: string): string {
  const value = form.get(name);
  return typeof value === 'string' ? value.trim() : '';
}

function lang(form: FormData): Language {
  const value = text(form, 'lang');
  return isSupportedLanguage(value) ? value : 'en';
}

/** Only same-site relative paths under the language (no open redirects). */
function back(form: FormData, fallback: string): string {
  const value = text(form, 'back');
  return /^\/(en|ar)(\/[\w\-/]*)?(\?[\w\-=&%.]*)?$/.test(value) ? value : fallback;
}

function withParam(path: string, name: string, value: string): string {
  const url = new URL(path, 'http://admin.local');
  url.searchParams.set(name, value);
  return `${url.pathname}${url.search}`;
}

function failure(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401 && error.code !== 'invalid_credentials') return 'session_expired';
    return error.code;
  }
  throw error;
}

async function act(form: FormData, run: () => Promise<unknown>, fallback: string): Promise<never> {
  const target = back(form, fallback);
  let error: string | null = null;
  try {
    await run();
  } catch (caught) {
    error = failure(caught);
  }
  if (error === 'session_expired') redirect(`/${lang(form)}/sign-in?error=session_expired`);
  redirect(error ? withParam(target, 'error', error) : withParam(target, 'done', '1'));
}

// --- sign-in ---------------------------------------------------------------------------------------
export async function signInAction(form: FormData): Promise<void> {
  const language = lang(form);
  const email = text(form, 'email').toLowerCase();
  let code: string | null = null;
  try {
    const result = await anonymousClient().signIn({ email, password: String(form.get('password') ?? '') });
    await storePending({ token: result.access_token, mfa: result.mfa, factorId: result.factor_id, email });
  } catch (error) {
    code = failure(error);
  }
  redirect(code ? `/${language}/sign-in?error=${code}` : `/${language}/sign-in/totp`);
}

export type EnrolState = {
  enrolment: Pick<TotpEnrolment, 'factor_id' | 'secret' | 'qr_code'> | null;
  error: string | null;
};

/** Starts TOTP set-up; the QR code and key go to the page once (never stored by the admin). */
export async function enrolAction(_: EnrolState, form: FormData): Promise<EnrolState> {
  const pending = await readPending();
  if (!pending) redirect(`/${lang(form)}/sign-in?error=session_expired`);
  try {
    const { factor_id, secret, qr_code } = await anonymousClient(pending.token).enrol();
    return { enrolment: { factor_id, secret, qr_code }, error: null };
  } catch (error) {
    return { enrolment: null, error: failure(error) };
  }
}

export async function verifyAction(form: FormData): Promise<void> {
  const language = lang(form);
  const pending = await readPending();
  if (!pending) redirect(`/${language}/sign-in?error=session_expired`);
  const factorId = text(form, 'factor_id') || pending.factorId || '';
  let code: string | null = null;
  try {
    await storeSession(
      await anonymousClient(pending.token).verify({ factor_id: factorId, code: text(form, 'code') }),
    );
  } catch (error) {
    code = failure(error);
  }
  if (code === 'session_expired') redirect(`/${language}/sign-in?error=session_expired`);
  redirect(code ? `/${language}/sign-in/totp?error=${code}` : `/${language}/dashboard`);
}

export async function signOutAction(form: FormData): Promise<void> {
  try {
    await (await staffClient()).signOut();
  } catch {
    // ended already, or the API is down: the cookies go either way
  }
  await clearSession();
  redirect(`/${lang(form)}/sign-in`);
}

export async function forgotPasswordAction(form: FormData): Promise<void> {
  const language = lang(form);
  let code: string | null = null;
  try {
    await anonymousClient().forgotPassword({ email: text(form, 'email'), language });
  } catch (error) {
    code = failure(error);
  }
  redirect(code ? `/${language}/password?error=${code}` : `/${language}/password?sent=1`);
}

export async function setPasswordAction(form: FormData): Promise<void> {
  const language = lang(form);
  let code: string | null = null;
  try {
    await anonymousClient().setPassword({
      email: text(form, 'email'),
      code: text(form, 'code'),
      password: String(form.get('password') ?? ''),
    });
  } catch (error) {
    code = failure(error);
  }
  redirect(code ? `/${language}/password?error=${code}` : `/${language}/sign-in?password=1`);
}

// --- operations ----------------------------------------------------------------------------------
export async function moveCaseAction(form: FormData): Promise<void> {
  const id = text(form, 'case_id');
  await act(
    form,
    async () =>
      (await staffClient()).moveCase(id, {
        to: text(form, 'to') as CaseStatus,
        resolution: text(form, 'resolution') || null,
      }),
    `/${lang(form)}/cases/${id}`,
  );
}

export async function restrictAction(form: FormData): Promise<void> {
  const days = Number(text(form, 'days'));
  await act(
    form,
    async () =>
      (await staffClient()).restrict(text(form, 'user_id'), {
        reason: text(form, 'reason'),
        message: text(form, 'message') || null,
        days: Number.isInteger(days) && days > 0 ? days : null,
        case_id: text(form, 'case_id') || null,
      }),
    `/${lang(form)}/accounts`,
  );
}

export async function liftAction(form: FormData): Promise<void> {
  await act(
    form,
    async () => (await staffClient()).lift(text(form, 'restriction_id')),
    `/${lang(form)}/accounts`,
  );
}

export async function decideAppealAction(form: FormData): Promise<void> {
  await act(
    form,
    async () =>
      (await staffClient()).decideAppeal(text(form, 'appeal_id'), {
        outcome: text(form, 'outcome') === 'overturned' ? 'overturned' : 'upheld',
        note: text(form, 'note') || null,
      }),
    `/${lang(form)}/appeals`,
  );
}

export async function updateSupportAction(form: FormData): Promise<void> {
  await act(
    form,
    async () =>
      (await staffClient()).updateSupport(text(form, 'request_id'), text(form, 'status') as SupportStatus),
    `/${lang(form)}/support`,
  );
}

export async function setSwitchAction(form: FormData): Promise<void> {
  const name = text(form, 'name') === 'ai_profile' ? 'ai_profile' : 'matching';
  await act(
    form,
    async () =>
      (await staffClient()).setSwitch(name, {
        paused: text(form, 'paused') === 'true',
        reason: text(form, 'reason') || null,
      }),
    `/${lang(form)}/matching`,
  );
}

export async function updateLanguageAction(form: FormData): Promise<void> {
  const status = text(form, 'matching_status');
  await act(
    form,
    async () =>
      (await staffClient()).updateLanguage(
        text(form, 'code'),
        status === 'open' || status === 'closed' ? status : 'waitlist',
      ),
    `/${lang(form)}/languages`,
  );
}

export async function addUniversityAction(form: FormData): Promise<void> {
  await act(
    form,
    async () =>
      (await staffClient()).addUniversity({
        name: text(form, 'name'),
        short_name: text(form, 'short_name'),
        city: text(form, 'city') || null,
        country: text(form, 'country'),
        domains: text(form, 'domains')
          .split(/[\s,]+/)
          .filter(Boolean),
      }),
    `/${lang(form)}/universities`,
  );
}

export async function updateUniversityAction(form: FormData): Promise<void> {
  await act(
    form,
    async () =>
      (await staffClient()).updateUniversity(
        text(form, 'university_id'),
        text(form, 'status') === 'paused' ? 'paused' : 'active',
      ),
    `/${lang(form)}/universities`,
  );
}

export async function addInviteAction(form: FormData): Promise<void> {
  const days = Number(text(form, 'days'));
  await act(
    form,
    async () =>
      (await staffClient()).addInvite(text(form, 'university_id'), {
        label: text(form, 'label') || null,
        days: Number.isInteger(days) && days > 0 ? days : null,
      }),
    `/${lang(form)}/universities`,
  );
}

export async function revokeInviteAction(form: FormData): Promise<void> {
  await act(
    form,
    async () => (await staffClient()).revokeInvite(text(form, 'invite_id')),
    `/${lang(form)}/universities`,
  );
}

export async function createStaffAction(form: FormData): Promise<void> {
  await act(
    form,
    async () =>
      (await staffClient()).createStaff({
        email: text(form, 'email'),
        display_name: text(form, 'display_name'),
        role: text(form, 'role') as StaffRole,
        language: text(form, 'language') === 'ar' ? 'ar' : 'en',
      }),
    `/${lang(form)}/staff`,
  );
}

export async function updateStaffAction(form: FormData): Promise<void> {
  const role = text(form, 'role');
  const active = text(form, 'active');
  await act(
    form,
    async () =>
      (await staffClient()).updateStaff(text(form, 'member_id'), {
        ...(role ? { role: role as StaffRole } : {}),
        ...(active ? { active: active === 'true' } : {}),
      }),
    `/${lang(form)}/staff`,
  );
}

export async function resetMfaAction(form: FormData): Promise<void> {
  await act(
    form,
    async () => (await staffClient()).resetMfa(text(form, 'member_id')),
    `/${lang(form)}/staff`,
  );
}
