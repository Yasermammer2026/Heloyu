import { session } from '@/test-support/auth';
import { mockRouter } from '@/test-support/router';

import type { Campus, MyProfile, Onboarding, Settings } from '@heloyu/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import type { ReactNode } from 'react';

import { resetSessionForTests, startSession } from '@/features/auth/session';
import { api } from '@/lib/api';
import { switchToArabic } from '@/test-support/rtl';

import { HomeScreen } from '..';

jest.mock('@/lib/api', () => ({
  api: {
    myProfile: jest.fn(),
    onboarding: jest.fn(),
    campus: jest.fn(),
    settings: jest.fn(),
    questions: jest.fn(),
  },
}));
const mocked = jest.mocked(api);

const ARABIC = {
  code: 'ar',
  name: 'Arabic',
  native_name: 'عربي',
  script: 'Arab',
  direction: 'rtl' as const,
  parent_code: null,
  matching_status: 'open' as const,
  ui_localized: true,
  ai_supported: true,
  level_scale: 'cefr',
};
const PROFILE: MyProfile = {
  display_name: 'Lina',
  active_language: ARABIC,
  photo_visibility: 'hidden',
  photo: null,
  lines: [
    { field: 'home_region', value: 'Galway, Ireland', visibility: 'matches' },
    { field: 'days', value: 'Nurse, night shifts', visibility: 'close' },
    { field: 'reason', value: null, visibility: 'matches' },
    { field: 'age', value: '29', visibility: 'hidden' },
    { field: 'three_words', value: null, visibility: 'matches' },
    { field: 'university', value: null, visibility: 'matches' },
  ],
};
const ONBOARDING = {
  step: 'done',
  languages: { targets: [{ language: ARABIC, level: 'b1', active: true }], spoken: [] },
  profile: {},
  preferences: null,
  spark: false,
} as unknown as Onboarding;
const SETTINGS = { matching_paused: false } as Settings;
const NO_CAMPUS: Campus = { membership: null, invite: null };
const MEMBER: Campus = {
  membership: {
    university: { id: 'u1', name: 'Kestrel University', short_name: 'Kestrel', city: null, country: 'IE' },
    status: 'active',
    verified_at: '2026-12-01T00:00:00Z',
    expires_at: '2027-12-01T00:00:00Z',
  },
  invite: null,
};

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
const show = () => render(<HomeScreen />, { wrapper });

beforeEach(async () => {
  resetSessionForTests();
  for (const fn of Object.values(mocked)) fn.mockReset();
  await startSession(session());
  mocked.myProfile.mockResolvedValue(PROFILE);
  mocked.onboarding.mockResolvedValue(ONBOARDING);
  mocked.campus.mockResolvedValue(NO_CAMPUS);
  mocked.settings.mockResolvedValue(SETTINGS);
  mocked.questions.mockResolvedValue({ version: 1, questions: [], answers: [], ready_for_matching: true });
});

test('greets the person and summarises what they told us, nothing more', async () => {
  await show();
  expect(await screen.findByTestId('home-greeting')).toHaveTextContent(/Hello, .*Lina.*\./);
  expect(await screen.findByTestId('home-language')).toHaveTextContent(/عربي/);
  expect(screen.getByTestId('home-language')).toHaveTextContent(/Arabic/);
  expect(screen.getByTestId('home-language')).toHaveTextContent(/I get by/);
  // Regression: the native name keeps its own direction but sits at the card's start edge, beside the
  // other lines, rather than jumping to the far side when its script runs the other way.
  expect(screen.getByText(/عربي/)).toHaveStyle({ textAlign: 'left', writingDirection: 'rtl' });
  // Honest about what isn't built yet, and no promise of a notification.
  expect(screen.getByTestId('home-introductions')).toHaveTextContent(/Introductions open soon/);
  expect(screen.getByTestId('home-introductions')).not.toHaveTextContent(/notify|let you know/i);
  // Lines filled in: home and days of four editable lines (age and university are not counted).
  expect(
    screen.getByRole('button', { name: /Profile and settings, Lines filled in: 2 of 4/ }),
  ).toBeOnTheScreen();
  expect(screen.queryByTestId('home-campus')).toBeNull();
  expect(screen.queryByTestId('home-paused')).toBeNull();
});

test('profile and settings are one tap away, from the card and the header', async () => {
  await show();
  await fireEvent.press(await screen.findByTestId('open-profile'));
  expect(mockRouter.push).toHaveBeenLastCalledWith('/profile');
  await fireEvent.press(screen.getByRole('button', { name: 'Profile and settings' }));
  expect(mockRouter.push).toHaveBeenCalledTimes(2);
});

test('an active university membership is shown; paused matching is said plainly', async () => {
  mocked.campus.mockResolvedValue(MEMBER);
  mocked.settings.mockResolvedValue({ matching_paused: true } as Settings);
  await show();
  expect(await screen.findByTestId('home-campus')).toHaveTextContent(/Campus · Kestrel/);
  expect(await screen.findByTestId('home-paused')).toHaveTextContent(/Matching is paused/);
});

test('until the questions about you are answered, home asks for them first', async () => {
  mocked.questions.mockResolvedValue({ version: 1, questions: [], answers: [], ready_for_matching: false });
  await show();
  await fireEvent.press(await screen.findByRole('button', { name: /A few questions first/ }));
  expect(mockRouter.push).toHaveBeenCalledWith('/questions');
});

test('once ready, the questions card is gone', async () => {
  await show();
  await screen.findByTestId('home-greeting');
  await waitFor(() => expect(mocked.questions).toHaveBeenCalled());
  expect(screen.queryByTestId('home-questions')).toBeNull();
});

test('without a name it still greets warmly', async () => {
  mocked.myProfile.mockResolvedValue({ ...PROFILE, display_name: null });
  await show();
  expect(await screen.findByTestId('home-greeting')).toHaveTextContent('Hello, you.');
});

test('a failed load offers a retry', async () => {
  mocked.myProfile.mockRejectedValueOnce(new Error('down'));
  await show();
  await fireEvent.press(await screen.findByRole('button', { name: 'Try again' }));
  await waitFor(() => expect(mocked.myProfile).toHaveBeenCalledTimes(2));
  expect(await screen.findByTestId('home-greeting')).toBeOnTheScreen();
});

test('Arabic: translated, with the name isolated', async () => {
  await switchToArabic();
  await show();
  expect(await screen.findByTestId('home-greeting')).toHaveTextContent('مرحبًا يا \u2068Lina\u2069.');
  expect(screen.getByTestId('home-introductions')).toHaveTextContent(/التعارف يبدأ قريبًا/);
});
