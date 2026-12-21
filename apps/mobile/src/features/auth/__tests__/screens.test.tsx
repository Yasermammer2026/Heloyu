import { mockStore, session } from '@/test-support/auth';
import { mockParams, mockRouter } from '@/test-support/router';

import { ApiError } from '@heloyu/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import * as WebBrowser from 'expo-web-browser';
import type { ReactNode } from 'react';

import { api } from '@/lib/api';
import { setLanguage } from '@/providers/i18n';
import { switchToArabic } from '@/test-support/rtl';

import {
  EligibilityScreen,
  ForgotScreen,
  ResetScreen,
  SignedInScreen,
  SignInScreen,
  SignUpScreen,
  VerifyScreen,
  WelcomeScreen,
} from '..';
import { usePendingRegistration } from '../pending';
import { keys } from '../secure';
import { resetSessionForTests, startSession, useSession } from '../session';

jest.mock('@/lib/api', () => ({
  api: {
    authOptions: jest.fn(),
    legal: jest.fn(),
    register: jest.fn(),
    verify: jest.fn(),
    signIn: jest.fn(),
    signOut: jest.fn(),
    forgotPassword: jest.fn(),
    resetPassword: jest.fn(),
    oauthAuthorize: jest.fn(),
    oauthExchange: jest.fn(),
    confirmEligibility: jest.fn(),
  },
}));
jest.mock('@/providers/i18n', () => {
  const actual = jest.requireActual<typeof import('@/providers/i18n')>('@/providers/i18n');
  return { ...actual, setLanguage: jest.fn(() => Promise.resolve()) };
});

const mocked = jest.mocked(api);

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: Infinity },
      mutations: { retry: false, gcTime: Infinity },
    },
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

function legalDocument(kind: 'terms' | 'privacy' | 'community_rules', locale: 'en' | 'ar') {
  return {
    kind,
    version: 'draft-2026-12',
    locale,
    title: `${kind} title`,
    body: `${kind} body`,
    is_draft: true,
  };
}

beforeEach(() => {
  resetSessionForTests();
  usePendingRegistration.setState({ body: null });
  for (const fn of Object.values(mocked)) fn.mockReset();
  mocked.authOptions.mockResolvedValue({ providers: [], minimum_age: 18, password_min_length: 10 });
  mocked.legal.mockImplementation(async (kind, locale) => legalDocument(kind, locale));
});

async function fillSignUp(
  overrides: Partial<Record<'email' | 'password' | 'day' | 'month' | 'year', string>> = {},
) {
  const values = {
    email: 'ada@example.com',
    password: 'correct horse battery',
    day: '5',
    month: '3',
    year: '1990',
    ...overrides,
  };
  await fireEvent.changeText(screen.getByTestId('sign-up-email'), values.email);
  await fireEvent.changeText(screen.getByTestId('sign-up-password'), values.password);
  await fireEvent.changeText(screen.getByTestId('birthday-day'), values.day);
  await fireEvent.changeText(screen.getByTestId('birthday-month'), values.month);
  await fireEvent.changeText(screen.getByTestId('birthday-year'), values.year);
}

/** Renders the welcome screen and lets the sign-in options request settle. */
async function renderWelcome(onStudent?: () => void) {
  await render(<WelcomeScreen onStudent={onStudent} />, { wrapper });
  // Let the sign-in options load inside act, so no update lands after the test.
  await waitFor(() => expect(mocked.authOptions).toHaveBeenCalled());
  await act(async () => {});
}

describe('welcome (V3 p. 3)', () => {
  test('shows email, student and sign-in entries; hides providers the API does not offer', async () => {
    await renderWelcome();
    expect(screen.getByText('Hello, you.')).toBeOnTheScreen();
    expect(screen.getByRole('button', { name: 'Email' })).toBeOnTheScreen();
    expect(screen.getByRole('button', { name: 'Student? Use your uni email' })).toBeOnTheScreen();
    expect(screen.getByText('18+ · private by default')).toBeOnTheScreen();
    await waitFor(() => expect(mocked.authOptions).toHaveBeenCalled());
    expect(screen.queryByTestId('welcome-google')).toBeNull();
    expect(screen.queryByTestId('welcome-apple')).toBeNull();
    expect(screen.getByRole('image', { name: 'Hello in many languages' })).toBeOnTheScreen();
  });

  test('entries navigate to sign-up, student sign-up and sign-in', async () => {
    await renderWelcome();
    await fireEvent.press(screen.getByTestId('welcome-email'));
    expect(mockRouter.push).toHaveBeenLastCalledWith('/sign-up');
    await fireEvent.press(screen.getByTestId('welcome-student'));
    expect(mockRouter.push).toHaveBeenLastCalledWith({ pathname: '/sign-up', params: { student: '1' } });
    await fireEvent.press(screen.getByTestId('welcome-sign-in'));
    expect(mockRouter.push).toHaveBeenLastCalledWith('/sign-in');
  });

  test('choosing the student entry is remembered for Campus after onboarding', async () => {
    const onStudent = jest.fn();
    await renderWelcome(onStudent);
    await fireEvent.press(screen.getByTestId('welcome-student'));
    expect(onStudent).toHaveBeenCalledTimes(1);
  });

  test('the language button switches to Arabic', async () => {
    await renderWelcome();
    await fireEvent.press(screen.getByTestId('language-toggle'));
    expect(setLanguage).toHaveBeenCalledWith('ar');
  });

  test('configured providers appear, and Google sign-in starts a session', async () => {
    mocked.authOptions.mockResolvedValue({
      providers: ['google', 'apple'],
      minimum_age: 18,
      password_min_length: 10,
    });
    mocked.oauthAuthorize.mockResolvedValue({ authorize_url: 'http://localhost:9999/authorize' });
    mocked.oauthExchange.mockResolvedValue(session({}, { status: 'pending_eligibility' }));
    jest.mocked(WebBrowser.openAuthSessionAsync).mockResolvedValue({
      type: 'success',
      url: 'heloyu://auth/callback?code=c0de',
    });
    await renderWelcome();
    expect(await screen.findByTestId('welcome-apple')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('welcome-google'));
    await waitFor(() => expect(useSession.getState().phase).toBe('signedIn'));
    expect(mocked.oauthAuthorize).toHaveBeenCalledWith('google', expect.any(String));
    expect(mockStore.get(keys.refreshToken)).toBe('refresh-1');
  });

  test('a cancelled provider sign-in shows no error; a failed one does', async () => {
    mocked.authOptions.mockResolvedValue({ providers: ['google'], minimum_age: 18, password_min_length: 10 });
    mocked.oauthAuthorize.mockResolvedValue({ authorize_url: 'http://localhost:9999/authorize' });
    jest
      .mocked(WebBrowser.openAuthSessionAsync)
      .mockResolvedValue({ type: 'cancel' as WebBrowser.WebBrowserResultType });
    await renderWelcome();
    await fireEvent.press(await screen.findByTestId('welcome-google'));
    await waitFor(() => expect(WebBrowser.openAuthSessionAsync).toHaveBeenCalled());
    expect(screen.queryByTestId('auth-error')).toBeNull();
    mocked.oauthAuthorize.mockRejectedValue(new ApiError(404, 'provider_unavailable', 'x'));
    await fireEvent.press(screen.getByTestId('welcome-google'));
    expect(await screen.findByText('That sign-in option isn’t available.')).toBeOnTheScreen();
  });

  test('in Arabic the welcome screen is translated', async () => {
    await switchToArabic();
    await renderWelcome();
    expect(screen.getByText('مرحبًا، أنت.')).toBeOnTheScreen();
    expect(screen.getByRole('button', { name: 'لدي حساب' })).toBeOnTheScreen();
    expect(screen.getByRole('button', { name: 'اللغة: العربية. التبديل إلى الإنجليزية' })).toBeOnTheScreen();
  });
});

describe('sign-up', () => {
  test('checks every field before calling the API', async () => {
    await render(<SignUpScreen />, { wrapper });
    await waitFor(() => expect(screen.getByTestId('sign-up-submit')).toBeEnabled());
    await fireEvent.press(screen.getByTestId('sign-up-submit'));
    expect(screen.getAllByText('Required.')).toHaveLength(3);
    expect(screen.getByText('You need to agree to continue.')).toBeOnTheScreen();
    expect(mocked.register).not.toHaveBeenCalled();
  });

  test('refuses short passwords, bad emails and under-18 dates of birth on the device', async () => {
    await render(<SignUpScreen />, { wrapper });
    await fillSignUp({ email: 'ada@', password: 'short', year: String(new Date().getUTCFullYear() - 10) });
    await fireEvent.press(screen.getByTestId('sign-up-agree'));
    await waitFor(() => expect(screen.getByTestId('sign-up-submit')).toBeEnabled());
    await fireEvent.press(screen.getByTestId('sign-up-submit'));
    expect(screen.getByText('Enter a valid email.')).toBeOnTheScreen();
    expect(screen.getByText('Use at least 10 characters.')).toBeOnTheScreen();
    expect(screen.getByText('You must be 18 or older.')).toBeOnTheScreen();
    expect(mocked.register).not.toHaveBeenCalled();
  });

  test('sends the form with the current legal versions and a device binding, then asks for the code', async () => {
    mocked.register.mockResolvedValue({ status: 'accepted' });
    await render(<SignUpScreen />, { wrapper });
    await fillSignUp();
    await fireEvent.press(screen.getByTestId('sign-up-agree'));
    await waitFor(() => expect(screen.getByTestId('sign-up-submit')).toBeEnabled());
    await fireEvent.press(screen.getByTestId('sign-up-submit'));
    await waitFor(() =>
      expect(mockRouter.push).toHaveBeenCalledWith({
        pathname: '/verify',
        params: { email: 'ada@example.com' },
      }),
    );
    expect(mocked.register).toHaveBeenCalledWith({
      email: 'ada@example.com',
      password: 'correct horse battery',
      date_of_birth: '1990-03-05',
      terms_version: 'draft-2026-12',
      privacy_version: 'draft-2026-12',
      accept_terms: true,
      language: 'en',
      device_binding: mockStore.get(keys.deviceBinding),
    });
    expect(usePendingRegistration.getState().body?.email).toBe('ada@example.com');
  });

  test('shows the API’s field and form errors', async () => {
    mocked.register.mockRejectedValueOnce(
      new ApiError(422, 'validation_failed', 'x', { fields: { date_of_birth: ['under_minimum_age'] } }),
    );
    mocked.register.mockRejectedValueOnce(new ApiError(429, 'rate_limited', 'x'));
    await render(<SignUpScreen />, { wrapper });
    await fillSignUp();
    await fireEvent.press(screen.getByTestId('sign-up-agree'));
    await waitFor(() => expect(screen.getByTestId('sign-up-submit')).toBeEnabled());
    await fireEvent.press(screen.getByTestId('sign-up-submit'));
    expect(await screen.findByText('You must be 18 or older.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('sign-up-submit'));
    expect(await screen.findByText('Too many tries. Wait a little and try again.')).toBeOnTheScreen();
  });

  test('the Terms open in a sheet marked as a draft', async () => {
    await render(<SignUpScreen />, { wrapper });
    await fireEvent.press(screen.getByTestId('read-terms'));
    expect(await screen.findByText('terms body')).toBeOnTheScreen();
    expect(screen.getByTestId('legal-draft')).toHaveTextContent('Draft: pending legal review');
  });

  test('if the legal documents cannot load, the form says so and cannot be sent', async () => {
    mocked.legal.mockRejectedValue(new ApiError(0, 'network_error', 'x'));
    await render(<SignUpScreen />, { wrapper });
    expect(await screen.findByText('You’re offline. Check your connection.')).toBeOnTheScreen();
    expect(screen.getByTestId('sign-up-submit')).toBeDisabled();
  });

  test('students see a note about adding their uni email next', async () => {
    mockParams.current = { student: '1' };
    await render(<SignUpScreen />, { wrapper });
    expect(screen.getByText('You’ll add your uni email after a few quick questions.')).toBeOnTheScreen();
  });

  test('in Arabic the labels are translated and Arabic digits are accepted', async () => {
    await switchToArabic();
    mocked.register.mockResolvedValue({ status: 'accepted' });
    await render(<SignUpScreen />, { wrapper });
    expect(screen.getByText('أنشئ حسابك')).toBeOnTheScreen();
    await fillSignUp({ day: '٥', month: '٣', year: '١٩٩٠' });
    await fireEvent.press(screen.getByTestId('sign-up-agree'));
    await waitFor(() => expect(screen.getByTestId('sign-up-submit')).toBeEnabled());
    await fireEvent.press(screen.getByTestId('sign-up-submit'));
    await waitFor(() => expect(mocked.register).toHaveBeenCalled());
    expect(mocked.register.mock.calls[0]?.[0]).toMatchObject({ date_of_birth: '1990-03-05', language: 'ar' });
  });
});

describe('verify code', () => {
  const pending = {
    email: 'ada@example.com',
    password: 'correct horse battery',
    date_of_birth: '1990-03-05',
    terms_version: 'v',
    privacy_version: 'v',
    accept_terms: true as const,
    language: 'en' as const,
    device_binding: 'd'.repeat(43),
  };

  beforeEach(() => {
    mockParams.current = { email: 'ada@example.com' };
  });

  test('a correct code starts the session and clears the pending form', async () => {
    usePendingRegistration.setState({ body: pending });
    mocked.verify.mockResolvedValue(session());
    await render(<VerifyScreen />, { wrapper });
    expect(screen.getByText(/We sent a 6-digit code to/)).toBeOnTheScreen();
    await fireEvent.changeText(screen.getByTestId('verify-code'), '12a3456');
    await fireEvent.press(screen.getByTestId('verify-submit'));
    await waitFor(() => expect(mockRouter.replace).toHaveBeenCalledWith('/'));
    expect(mocked.verify).toHaveBeenCalledWith({
      email: 'ada@example.com',
      code: '123456',
      device_binding: mockStore.get(keys.deviceBinding),
    });
    expect(useSession.getState().phase).toBe('signedIn');
    expect(usePendingRegistration.getState().body).toBeNull();
  });

  test('short codes are refused locally; wrong and expired codes show the API reason', async () => {
    mocked.verify.mockRejectedValueOnce(new ApiError(400, 'invalid_code', 'x'));
    mocked.verify.mockRejectedValueOnce(new ApiError(403, 'verification_device_mismatch', 'x'));
    await render(<VerifyScreen />, { wrapper });
    await fireEvent.changeText(screen.getByTestId('verify-code'), '123');
    await fireEvent.press(screen.getByTestId('verify-submit'));
    expect(screen.getByText('Enter the 6 digits.')).toBeOnTheScreen();
    await fireEvent.changeText(screen.getByTestId('verify-code'), '000000');
    await fireEvent.press(screen.getByTestId('verify-submit'));
    expect(await screen.findByText('That code isn’t right.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('verify-submit'));
    expect(await screen.findByText('Use the phone where you asked for the code.')).toBeOnTheScreen();
  });

  test('a new code can be requested after the cooldown', async () => {
    jest.useFakeTimers();
    usePendingRegistration.setState({ body: pending });
    mocked.register.mockResolvedValue({ status: 'accepted' });
    await render(<VerifyScreen />, { wrapper });
    expect(screen.getByTestId('verify-resend')).toBeDisabled();
    expect(screen.getByText('New code in 30 s')).toBeOnTheScreen();
    for (let second = 0; second < 30; second += 1) {
      await act(async () => {
        jest.advanceTimersByTime(1000);
      });
    }
    expect(screen.getByTestId('verify-resend')).toBeEnabled();
    await fireEvent.press(screen.getByTestId('verify-resend'));
    await waitFor(() => expect(mocked.register).toHaveBeenCalledWith(pending));
    expect(await screen.findByText('New code sent.')).toBeOnTheScreen();
    jest.useRealTimers();
  });

  test('without the form in memory there is no resend, only "use another email"', async () => {
    await render(<VerifyScreen />, { wrapper });
    expect(screen.queryByTestId('verify-resend')).toBeNull();
    await fireEvent.press(screen.getByTestId('verify-change-email'));
    expect(mockRouter.replace).toHaveBeenCalledWith('/sign-up');
  });
});

describe('sign-in', () => {
  async function signIn(email: string, password: string) {
    await fireEvent.changeText(screen.getByTestId('sign-in-email'), email);
    await fireEvent.changeText(screen.getByTestId('sign-in-password'), password);
    await fireEvent.press(screen.getByTestId('sign-in-submit'));
  }

  test('signs in and returns to the entry gate', async () => {
    mocked.signIn.mockResolvedValue(session());
    await render(<SignInScreen />, { wrapper });
    await signIn(' ada@example.com ', 'correct horse battery');
    await waitFor(() => expect(mockRouter.replace).toHaveBeenCalledWith('/'));
    expect(mocked.signIn).toHaveBeenCalledWith({
      email: 'ada@example.com',
      password: 'correct horse battery',
    });
  });

  test('requires both fields, and the same message for any wrong email or password', async () => {
    mocked.signIn.mockRejectedValue(new ApiError(401, 'invalid_credentials', 'x'));
    await render(<SignInScreen />, { wrapper });
    await fireEvent.press(screen.getByTestId('sign-in-submit'));
    expect(screen.getAllByText('Required.')).toHaveLength(2);
    expect(mocked.signIn).not.toHaveBeenCalled();
    await signIn('ada@example.com', 'wrong password');
    expect(await screen.findByText('Email or password is incorrect.')).toBeOnTheScreen();
  });

  test('unverified and restricted accounts get their own guidance', async () => {
    mocked.signIn.mockRejectedValueOnce(new ApiError(403, 'email_not_verified', 'x'));
    mocked.signIn.mockRejectedValueOnce(new ApiError(403, 'account_restricted', 'x'));
    await render(<SignInScreen />, { wrapper });
    await signIn('ada@example.com', 'correct horse battery');
    expect(await screen.findByText('Confirm your email first. We can send a new code.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('sign-in-sign-up'));
    expect(mockRouter.push).toHaveBeenCalledWith('/sign-up');
    await fireEvent.press(screen.getByTestId('sign-in-submit'));
    expect(await screen.findByText('This account is restricted. Contact support.')).toBeOnTheScreen();
  });

  test('"Forgot password?" carries the typed email', async () => {
    await render(<SignInScreen />, { wrapper });
    await fireEvent.changeText(screen.getByTestId('sign-in-email'), 'ada@example.com');
    await fireEvent.press(screen.getByTestId('sign-in-forgot'));
    expect(mockRouter.push).toHaveBeenCalledWith({
      pathname: '/forgot',
      params: { email: 'ada@example.com' },
    });
  });

  test('the password can be shown and hidden', async () => {
    await render(<SignInScreen />, { wrapper });
    expect(screen.getByTestId('sign-in-password')).toHaveProp('secureTextEntry', true);
    await fireEvent.press(screen.getByTestId('sign-in-password-toggle'));
    expect(screen.getByTestId('sign-in-password')).toHaveProp('secureTextEntry', false);
    expect(screen.getByRole('button', { name: 'Hide password' })).toBeOnTheScreen();
  });
});

describe('password reset', () => {
  test('asks for a code with the device binding and opens the reset screen', async () => {
    mockParams.current = { email: 'ada@example.com' };
    mocked.forgotPassword.mockResolvedValue({ status: 'accepted' });
    await render(<ForgotScreen />, { wrapper });
    expect(screen.getByTestId('forgot-email')).toHaveProp('value', 'ada@example.com');
    await fireEvent.press(screen.getByTestId('forgot-submit'));
    await waitFor(() =>
      expect(mockRouter.push).toHaveBeenCalledWith({
        pathname: '/reset',
        params: { email: 'ada@example.com' },
      }),
    );
    expect(mocked.forgotPassword).toHaveBeenCalledWith({
      email: 'ada@example.com',
      device_binding: mockStore.get(keys.deviceBinding),
      language: 'en',
    });
  });

  test('forgot: invalid emails are refused locally and API errors are shown', async () => {
    mocked.forgotPassword.mockRejectedValue(new ApiError(429, 'rate_limited', 'x'));
    await render(<ForgotScreen />, { wrapper });
    await fireEvent.press(screen.getByTestId('forgot-submit'));
    expect(screen.getByText('Required.')).toBeOnTheScreen();
    await fireEvent.changeText(screen.getByTestId('forgot-email'), 'ada@example.com');
    await fireEvent.press(screen.getByTestId('forgot-submit'));
    expect(await screen.findByText('Too many tries. Wait a little and try again.')).toBeOnTheScreen();
  });

  test('reset: validates, shows field errors from the API, then signs in', async () => {
    mockParams.current = { email: 'ada@example.com' };
    mocked.resetPassword.mockRejectedValueOnce(
      new ApiError(422, 'validation_failed', 'x', { fields: { new_password: ['same_password'] } }),
    );
    mocked.resetPassword.mockRejectedValueOnce(new ApiError(400, 'code_expired', 'x'));
    mocked.resetPassword.mockResolvedValueOnce(session());
    await render(<ResetScreen />, { wrapper });
    await fireEvent.press(screen.getByTestId('reset-submit'));
    expect(screen.getByText('Enter the 6 digits.')).toBeOnTheScreen();
    expect(screen.getByText('Required.')).toBeOnTheScreen();
    await fireEvent.changeText(screen.getByTestId('reset-code'), '123456');
    await fireEvent.changeText(screen.getByTestId('reset-password'), 'a brand new password');
    await fireEvent.press(screen.getByTestId('reset-submit'));
    expect(await screen.findByText('Choose a password you haven’t used here.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('reset-submit'));
    expect(await screen.findByText('This code has expired. Ask for a new one.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('reset-submit'));
    await waitFor(() => expect(mockRouter.replace).toHaveBeenCalledWith('/'));
    expect(mocked.resetPassword).toHaveBeenLastCalledWith({
      email: 'ada@example.com',
      code: '123456',
      new_password: 'a brand new password',
      device_binding: mockStore.get(keys.deviceBinding),
    });
  });
});

describe('eligibility (after Google or Apple)', () => {
  beforeEach(async () => {
    await startSession(session({}, { status: 'pending_eligibility', email: null }));
  });

  test('requires a date of birth and agreement, then updates the account', async () => {
    mocked.confirmEligibility.mockResolvedValue({ ...session().account, status: 'onboarding' });
    await render(<EligibilityScreen />, { wrapper });
    await waitFor(() => expect(screen.getByTestId('eligibility-submit')).toBeEnabled());
    await fireEvent.press(screen.getByTestId('eligibility-submit'));
    expect(screen.getByText('Required.')).toBeOnTheScreen();
    expect(screen.getByText('You need to agree to continue.')).toBeOnTheScreen();
    await fireEvent.changeText(screen.getByTestId('birthday-day'), '19');
    await fireEvent.changeText(screen.getByTestId('birthday-month'), '12');
    await fireEvent.changeText(screen.getByTestId('birthday-year'), '2000');
    await fireEvent.press(screen.getByTestId('eligibility-agree'));
    await fireEvent.press(screen.getByTestId('eligibility-submit'));
    await waitFor(() => expect(useSession.getState().account?.status).toBe('onboarding'));
    expect(mocked.confirmEligibility).toHaveBeenCalledWith({
      date_of_birth: '2000-12-19',
      terms_version: 'draft-2026-12',
      privacy_version: 'draft-2026-12',
    });
  });

  test('shows the API’s answers and can sign out instead', async () => {
    mocked.confirmEligibility.mockRejectedValueOnce(
      new ApiError(422, 'validation_failed', 'x', { fields: { date_of_birth: ['date_implausible'] } }),
    );
    mocked.confirmEligibility.mockRejectedValueOnce(new ApiError(409, 'legal_version_outdated', 'x'));
    mocked.signOut.mockResolvedValue(undefined);
    await render(<EligibilityScreen />, { wrapper });
    await fireEvent.changeText(screen.getByTestId('birthday-day'), '1');
    await fireEvent.changeText(screen.getByTestId('birthday-month'), '1');
    await fireEvent.changeText(screen.getByTestId('birthday-year'), '1950');
    await fireEvent.press(screen.getByTestId('eligibility-agree'));
    await waitFor(() => expect(screen.getByTestId('eligibility-submit')).toBeEnabled());
    await fireEvent.press(screen.getByTestId('eligibility-submit'));
    expect(await screen.findByText('Check the year.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('eligibility-submit'));
    expect(await screen.findByText('The terms changed. Please review them again.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('eligibility-sign-out'));
    await waitFor(() => expect(useSession.getState().phase).toBe('signedOut'));
  });
});

describe('signed in', () => {
  test('shows the account and signs out here or everywhere', async () => {
    await startSession(session());
    mocked.signOut.mockResolvedValue(undefined);
    await render(<SignedInScreen />, { wrapper });
    expect(screen.getByText('You’re in.')).toBeOnTheScreen();
    expect(screen.getByTestId('signed-in-email')).toHaveTextContent(/ada@example\.com/);
    await fireEvent.press(screen.getByRole('button', { name: 'Profile and settings' }));
    expect(mockRouter.push).toHaveBeenLastCalledWith('/profile');
    await fireEvent.press(screen.getByTestId('sign-out-everywhere'));
    await waitFor(() => expect(useSession.getState().phase).toBe('signedOut'));
    expect(mocked.signOut).toHaveBeenCalledWith(true);
  });
});
