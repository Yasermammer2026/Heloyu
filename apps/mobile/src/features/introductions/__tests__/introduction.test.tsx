import { session } from '@/test-support/auth';
import { mockParams, mockRouter } from '@/test-support/router';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ApiError, type Onboarding } from '@heloyu/api-client';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import type { ReactElement } from 'react';

import { resetSessionForTests, startSession } from '@/features/auth/session';
import { api } from '@/lib/api';
import { introduction, matching, person } from '@/test-support/people';
import { queryWrapper } from '@/test-support/query';
import { switchToArabic } from '@/test-support/rtl';

import { FindingScreen, IntroductionScreen } from '..';

jest.mock('@/lib/api', () => ({
  api: {
    matching: jest.fn(),
    changeMatching: jest.fn(),
    putPreferences: jest.fn(),
    onboarding: jest.fn(),
    myProfile: jest.fn(),
    interests: jest.fn(),
    introduction: jest.fn(),
    acceptIntroduction: jest.fn(),
    keepWaiting: jest.fn(),
    declineIntroduction: jest.fn(),
    withdrawIntroduction: jest.fn(),
    introductionPhoto: jest.fn(),
    block: jest.fn(),
    report: jest.fn(),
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
const ENGLISH = {
  ...ARABIC,
  code: 'en',
  name: 'English',
  native_name: 'English',
  script: 'Latn',
  direction: 'ltr' as const,
};
const ONBOARDING = {
  step: 'done',
  languages: {
    targets: [{ language: ARABIC, level: 'b1', active: true }],
    spoken: [ENGLISH],
    spoken_levels: { en: 'native' },
  },
  profile: { gender: 'woman', home_country: 'IE' },
  preferences: {
    interests: ['food'],
    modes: ['text'],
    formats: ['partner'],
    usually_free: ['evenings'],
    comfortable_with: 'women',
    scope: 'country',
    timezone: 'Europe/Dublin',
    frequency: 'weekly',
  },
  spark: false,
} as unknown as Onboarding;

const show = (ui: ReactElement) => render(ui, { wrapper: queryWrapper });

beforeEach(async () => {
  resetSessionForTests();
  for (const fn of Object.values(mocked)) fn.mockReset();
  await startSession(session());
  mocked.onboarding.mockResolvedValue(ONBOARDING);
  mocked.myProfile.mockResolvedValue({ display_name: 'Lina' } as never);
  mocked.interests.mockResolvedValue([{ code: 'food', name: 'Food and cooking' }] as never);
  mocked.matching.mockResolvedValue(matching([{ chosen: true }]));
});

describe('finding your people', () => {
  test('ready: one true status line, and starting asks the server to look', async () => {
    mocked.changeMatching.mockResolvedValue(matching([{ chosen: true, state: 'waiting' }]));
    await show(<FindingScreen />);
    expect(await screen.findByTestId('finding-status')).toHaveTextContent('Ready when you are.');
    await fireEvent.press(screen.getByRole('button', { name: 'Find a partner' }));
    await waitFor(() => expect(mocked.changeMatching).toHaveBeenCalledWith('partner', 'start'));
    expect(await screen.findByTestId('finding-status')).toHaveTextContent(/You can close the app/);
    expect(mocked.putPreferences).not.toHaveBeenCalled();
    // Looking: Tune holds Pause and Stop, each said plainly.
    await fireEvent.press(screen.getByRole('button', { name: 'Tune' }));
    mocked.changeMatching.mockResolvedValue(
      matching([{ chosen: true, state: 'paused', paused_reason: 'self' }]),
    );
    await fireEvent.press(screen.getByTestId('finding-pause'));
    await waitFor(() => expect(mocked.changeMatching).toHaveBeenLastCalledWith('partner', 'pause'));
    expect(await screen.findByTestId('finding-status')).toHaveTextContent(
      'Paused. Nobody new will be introduced.',
    );
    mocked.changeMatching.mockResolvedValue(matching([{ chosen: true, state: 'waiting' }]));
    await fireEvent.press(screen.getByRole('button', { name: 'Resume' }));
    await waitFor(() => expect(mocked.changeMatching).toHaveBeenLastCalledWith('partner', 'resume'));
  });

  test('a format you had not chosen is added to your preferences, keeping everything else, then started', async () => {
    mocked.putPreferences.mockResolvedValue(ONBOARDING);
    mocked.changeMatching.mockResolvedValue(
      matching([{ chosen: true }, { format: 'circle', chosen: true, state: 'waiting' }]),
    );
    mockParams.current = { format: 'circle' };
    await show(<FindingScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Join a circle' }));
    await waitFor(() => expect(mocked.changeMatching).toHaveBeenCalledWith('circle', 'start'));
    expect(mocked.putPreferences).toHaveBeenCalledWith({
      interests: ['food'],
      modes: ['text'],
      formats: ['partner', 'circle'],
      usually_free: ['evenings'],
      comfortable_with: 'women',
      gender: 'woman',
      scope: 'country',
      home_country: 'IE',
      timezone: 'Europe/Dublin',
    });
  });

  test('nobody fits yet: said only when true, with at most two things that could help', async () => {
    mocked.matching.mockResolvedValue(
      matching([
        {
          chosen: true,
          state: 'waiting',
          nobody_fits: true,
          suggestions: ['widen_scope', 'other_format', 'language_waitlist'],
        },
      ]),
    );
    await show(<FindingScreen />);
    expect(await screen.findByTestId('finding-status')).toHaveTextContent(/Nobody fits yet/);
    expect(screen.getByTestId('finding-suggestion-widen_scope')).toBeOnTheScreen();
    expect(screen.getByTestId('finding-suggestion-other_format')).toBeOnTheScreen();
    expect(screen.queryByTestId('finding-suggestion-language_waitlist')).toBeNull();
    await fireEvent.press(screen.getByTestId('finding-suggestion-widen_scope'));
    expect(mockRouter.push).toHaveBeenCalledWith('/profile?sheet=scope');
    // Trying the other way switches the screen to circles.
    await fireEvent.press(screen.getByTestId('finding-suggestion-other_format'));
    expect(screen.getByRole('header')).toHaveTextContent('Finding your circle');
  });

  test('an introduction waiting for you opens straight away', async () => {
    mocked.matching.mockResolvedValue(
      matching([
        {
          chosen: true,
          state: 'matched',
          introduction: {
            id: 'intro-7',
            format: 'partner',
            expires_at: '2026-12-25T09:00:00Z',
            my_response: 'pending',
          },
        },
      ]),
    );
    await show(<FindingScreen />);
    expect(await screen.findByText('redirect:/introduction/intro-7')).toBeOnTheScreen();
  });

  test('a refused start says so; switched off for everyone, Start is disabled', async () => {
    mocked.changeMatching.mockRejectedValue(new ApiError(409, 'matching_unavailable', 'x'));
    const view = await show(<FindingScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Find a partner' }));
    expect(await screen.findByTestId('finding-error')).toHaveTextContent('That didn’t work. Try again.');
    await view.unmount();
    mocked.matching.mockResolvedValue(matching([{ chosen: true }], { available: false }));
    await show(<FindingScreen />);
    expect(await screen.findByRole('button', { name: 'Find a partner' })).toBeDisabled();
  });

  test('a failed load offers a retry', async () => {
    mocked.matching.mockRejectedValueOnce(new Error('down'));
    await show(<FindingScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Try again' }));
    expect(await screen.findByTestId('finding-status')).toBeOnTheScreen();
  });
});

describe('an introduction', () => {
  beforeEach(() => {
    mockParams.current = { id: 'intro-1' };
  });

  test('partner: "Lina, meet Maya.", what you share, their hello, and the two choices', async () => {
    mocked.introduction.mockResolvedValue(
      introduction({
        facts: [
          { kind: 'each_others_language', value: null },
          { kind: 'interest', value: 'food' },
        ],
      }),
    );
    await show(<IntroductionScreen />);
    expect(await screen.findByTestId('introduction-heading')).toHaveTextContent(
      '\u2068Lina\u2069, meet \u2068Maya\u2069.',
    );
    expect(screen.getByTestId('introduction-facts')).toHaveTextContent(/You both like Food and cooking/);
    // The languages come first even when something else is shared too.
    expect(screen.getByTestId('introduction-languages')).toHaveTextContent(
      'You can help each other with \u2068Arabic\u2069 and \u2068English\u2069.',
    );
    expect(screen.getByTestId('introduction-hello')).toHaveTextContent(
      /I love questions that have no answer/,
    );
    expect(screen.getByTestId('introduction-choices')).toHaveTextContent('About 47 hours left to answer', {
      exact: false,
    });
    expect(screen.getByRole('button', { name: 'Not now' })).toBeOnTheScreen();
    // Only a test person carries the Test label (see below).
    expect(screen.queryByLabelText(/a test person/)).toBeNull();
  });

  test('a close dialect is always said, even when other things are shared', async () => {
    mocked.introduction.mockResolvedValue(
      introduction({
        facts: [
          { kind: 'related_dialect', value: null },
          { kind: 'mode', value: 'text' },
        ],
      }),
    );
    await show(<IntroductionScreen />);
    const facts = await screen.findByTestId('introduction-facts');
    expect(facts).toHaveTextContent(/You speak close dialects/);
    expect(facts).toHaveTextContent(/You both like texting/);
    expect(screen.queryByTestId('introduction-languages')).toBeNull();
  });

  test('Say hello, then wait; Take it back is there while you wait', async () => {
    mocked.introduction.mockResolvedValue(introduction());
    mocked.acceptIntroduction.mockResolvedValue(introduction({ my_response: 'accepted' }));
    await show(<IntroductionScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Say hello' }));
    expect(await screen.findByTestId('introduction-waiting')).toHaveTextContent(/We’ll let you know/);
    expect(screen.getByTestId('introduction-response')).toHaveTextContent(/We’ll let you know.*Take it back/);
    mocked.withdrawIntroduction.mockResolvedValue(introduction());
    await fireEvent.press(screen.getByRole('button', { name: 'Take it back' }));
    await waitFor(() => expect(mocked.withdrawIntroduction).toHaveBeenCalledWith('intro-1'));
    expect(await screen.findByRole('button', { name: 'Say hello' })).toBeOnTheScreen();
  });

  test('Not now ends it kindly', async () => {
    mocked.introduction.mockResolvedValue(introduction());
    mocked.declineIntroduction.mockResolvedValue(
      introduction({ state: 'declined', my_response: 'declined' }),
    );
    await show(<IntroductionScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Not now' }));
    expect(await screen.findByTestId('introduction-declined')).toHaveTextContent(/We’ll keep looking/);
  });

  test("both said hello: It's a yes, and the room opens from it", async () => {
    mocked.introduction.mockResolvedValue(
      introduction({ state: 'accepted', my_response: 'accepted', room_id: 'room-1' }),
    );
    await show(<IntroductionScreen />);
    expect(await screen.findByTestId('its-a-yes')).toHaveTextContent(/You both said hello/);
    await fireEvent.press(screen.getByRole('button', { name: 'Open your room' }));
    expect(mockRouter.replace).toHaveBeenCalledWith('/room/room-1');
  });

  test('backup explains fluency and lets the owner wait for exchange', async () => {
    mocked.introduction.mockResolvedValue(
      introduction({ format: 'circle', circle_kind: 'same_language', people: [], immediate_backup: true }),
    );
    mocked.keepWaiting.mockResolvedValue(introduction({ state: 'declined', my_response: 'declined' }));
    await show(<IntroductionScreen />);
    expect(await screen.findByTestId('backup-terms')).toHaveTextContent(
      /open for exchange yet.*nobody fluent/,
    );
    await fireEvent.press(screen.getByTestId('keep-waiting'));
    expect(await screen.findByTestId('introduction-declined')).toBeOnTheScreen();
  });
  test('exchange shows the two sides privately', async () => {
    mocked.introduction.mockResolvedValue(
      introduction({ format: 'circle', circle_kind: 'exchange', circle_languages: ['ar', 'en'], people: [] }),
    );
    await show(<IntroductionScreen />);
    expect(await screen.findByTestId('exchange-terms')).toHaveTextContent(
      /help with .*English.*practise .*Arabic/,
    );
    expect(screen.queryByTestId('keep-waiting')).toBeNull();
  });
  test('a forming circle: no names yet, only how many said yes', async () => {
    mocked.introduction.mockResolvedValue(
      introduction({ format: 'circle', people: [], said_yes: 1, size: 3 }),
    );
    await show(<IntroductionScreen />);
    expect(await screen.findByTestId('introduction-heading')).toHaveTextContent(
      'A circle for \u2068Arabic\u2069',
    );
    expect(screen.getByTestId('introduction-said-yes')).toHaveTextContent('1 of 3 said yes');
    expect(screen.queryByText('Maya')).toBeNull();
    expect(screen.queryByTestId('introduction-shield')).toBeNull();
  });

  test('a seat in an open circle says how many are in it', async () => {
    mocked.introduction.mockResolvedValue(
      introduction({ format: 'circle', people: [], seat: true, circle_members: 4, size: 5 }),
    );
    await show(<IntroductionScreen />);
    expect(await screen.findByTestId('introduction-heading')).toHaveTextContent('A seat for you');
    expect(screen.getByText(/4 people are in this circle now/)).toBeOnTheScreen();
  });

  test('expired, or gone (404), each says so with a way back', async () => {
    mocked.introduction.mockResolvedValue(introduction({ state: 'expired' }));
    const view = await show(<IntroductionScreen />);
    expect(await screen.findByTestId('introduction-expired')).toHaveTextContent(/This one has passed/);
    await view.unmount();
    mocked.introduction.mockRejectedValue(new ApiError(404, 'not_found', 'x'));
    await show(<IntroductionScreen />);
    expect(await screen.findByTestId('introduction-gone')).toHaveTextContent(/no longer available/);
  });

  test('safety: a report says it came from this introduction; blocking goes home', async () => {
    mocked.introduction.mockResolvedValue(introduction());
    mocked.block.mockResolvedValue(undefined);
    await show(<IntroductionScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Safety options' }));
    await fireEvent.press(screen.getByTestId('person-confirm'));
    await waitFor(() => expect(mocked.block).toHaveBeenCalledWith('maya'));
    await act(async () => undefined);
    expect(mockRouter.replace).toHaveBeenCalledWith('/home');
  });

  test('a test person carries the Test label', async () => {
    mocked.introduction.mockResolvedValue(introduction({ people: [person({ test: true })] }));
    await show(<IntroductionScreen />);
    expect(await screen.findByLabelText(/a test person/)).toBeOnTheScreen();
  });

  test('a failed answer is said, and the choices stay', async () => {
    mocked.introduction.mockResolvedValue(introduction());
    mocked.acceptIntroduction.mockRejectedValue(new ApiError(409, 'conflict', 'x'));
    await show(<IntroductionScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Say hello' }));
    expect(await screen.findByTestId('introduction-error')).toBeOnTheScreen();
    expect(screen.getByRole('button', { name: 'Say hello' })).toBeOnTheScreen();
  });

  test('Arabic: names isolated, the sentence translated, hours in Arabic plural', async () => {
    await switchToArabic();
    mocked.introduction.mockResolvedValue(
      introduction({
        facts: [
          { kind: 'mode', value: 'text' },
          { kind: 'mode', value: 'voice' },
          { kind: 'mode', value: 'video' },
        ],
      }),
    );
    await show(<IntroductionScreen />);
    expect(await screen.findByTestId('introduction-heading')).toHaveTextContent(/\u2068Lina\u2069/);
    expect(screen.getByTestId('introduction-facts')).toHaveTextContent('كلاكما يحب الكتابة', {
      exact: false,
    });
    expect(screen.getByTestId('introduction-facts')).toHaveTextContent('كلاكما يحب الصوت', { exact: false });
    expect(screen.getByTestId('introduction-facts')).toHaveTextContent('كلاكما يحب الفيديو', {
      exact: false,
    });
    expect(screen.getByRole('button', { name: 'ليس الآن' })).toBeOnTheScreen();
    expect(screen.getByRole('button', { name: 'أقول مرحبًا' })).toBeOnTheScreen();
    expect(screen.getByTestId('introduction-choices')).toHaveTextContent('بقيت نحو 47 ساعة للرد', {
      exact: false,
    });
  });
});

test.each([true, false])(
  'introductions use an approved summary or only authorized lines, approved %s',
  async (approved) => {
    mockParams.current = { id: 'intro-1' };
    mocked.introduction.mockResolvedValue(
      introduction({
        people: [
          person({
            lines: [{ field: 'reason', value: 'To travel' }],
            approved_page: approved
              ? { headline: 'Long walks', about: 'I explore on foot', reason: 'Visit friends' }
              : {},
          }),
        ],
      }),
    );
    await show(<IntroductionScreen />);
    await screen.findByTestId('introduction-heading');
    if (approved) {
      expect(screen.getByText('Long walks')).toBeOnTheScreen();
      expect(screen.getByText('I explore on foot')).toBeOnTheScreen();
      expect(screen.queryByText('To travel')).toBeNull();
      expect(screen.queryByText('Visit friends')).toBeNull();
      await fireEvent.press(screen.getByTestId('page-full'));
      expect(screen.getByText('Visit friends')).toBeOnTheScreen();
    } else {
      expect(screen.getByText('To travel')).toBeOnTheScreen();
      expect(screen.queryByTestId('page-public')).toBeNull();
    }
    expect(screen.queryByTestId('introduction-line-home_region')).toBeNull();
    expect(screen.getByTestId('introduction-say-hello')).toBeOnTheScreen();
    expect(screen.getByTestId('introduction-not-now')).toBeOnTheScreen();
  },
);

test('acceptance received through polling invalidates old Home rooms and matching', async () => {
  const client = new QueryClient({
    defaultOptions: { queries: { gcTime: Infinity, staleTime: Infinity, retry: false } },
  });
  client.setQueryData(['rooms'], []);
  client.setQueryData(['matching'], matching());
  mocked.introduction.mockResolvedValue(
    introduction({ state: 'accepted', my_response: 'accepted', room_id: 'room-1' }),
  );
  await render(
    <QueryClientProvider client={client}>
      <IntroductionScreen />
    </QueryClientProvider>,
  );
  expect(await screen.findByTestId('its-a-yes')).toBeOnTheScreen();
  expect(client.getQueryState(['rooms'])?.isInvalidated).toBe(true);
  expect(client.getQueryState(['matching'])?.isInvalidated).toBe(true);
  client.clear();
});

test('same-language room stacks both actions without automatically searching', async () => {
  mocked.matching.mockResolvedValue(
    matching([{ format: 'circle', chosen: true, state: 'matched', room_for_another: true }]),
  );
  mocked.introduction.mockResolvedValue(
    introduction({
      format: 'circle',
      circle_kind: 'same_language',
      state: 'accepted',
      my_response: 'accepted',
      room_id: 'room-1',
    }),
  );
  await show(<IntroductionScreen />);
  expect(await screen.findByTestId('look-exchange')).toBeOnTheScreen();
  expect(screen.getByTestId('joined-actions')).toHaveStyle({ flexDirection: 'column', flex: 1 });
  expect(mockRouter.replace).not.toHaveBeenCalled();
});
