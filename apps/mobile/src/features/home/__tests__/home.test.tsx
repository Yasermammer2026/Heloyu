import { session } from '@/test-support/auth';
import { mockRouter } from '@/test-support/router';

import type { Campus, MyProfile, Onboarding, Settings } from '@heloyu/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import type { ReactNode } from 'react';

import { resetSessionForTests, startSession } from '@/features/auth/session';
import { api } from '@/lib/api';
import { matching, person, roomContext, roomItem } from '@/test-support/people';
import { switchToArabic } from '@/test-support/rtl';

import { HomeScreen } from '..';

jest.mock('@/lib/api', () => ({
  api: {
    myProfile: jest.fn(),
    onboarding: jest.fn(),
    campus: jest.fn(),
    settings: jest.fn(),
    questions: jest.fn(),
    matching: jest.fn(),
    rooms: jest.fn(),
    hello: jest.fn(),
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
  mocked.matching.mockResolvedValue(matching());
  mocked.rooms.mockResolvedValue([]);
  mocked.hello.mockResolvedValue({ text: null });
});

test('"Hi Lina" and one hero: with nothing going on, Meet someone', async () => {
  await show();
  expect(await screen.findByTestId('home-greeting')).toHaveTextContent(/Hi .*Lina/);
  expect(await screen.findByTestId('home-hero-meet')).toHaveTextContent(/Meet someone/);
  await fireEvent.press(screen.getByRole('button', { name: 'Start' }));
  expect(mockRouter.push).toHaveBeenCalledWith('/finding');
  // Nothing invented: no unread counts, no "talk now", no times.
  expect(screen.queryByText(/unread|Talk now|free now/i)).toBeNull();
  expect(screen.queryByTestId('home-campus')).toBeNull();
  expect(screen.queryByTestId('home-paused')).toBeNull();
});

test('a waiting introduction comes first, ahead of an open room', async () => {
  mocked.matching.mockResolvedValue(
    matching([
      {
        format: 'partner',
        chosen: true,
        state: 'matched',
        introduction: {
          id: 'intro-9',
          format: 'partner',
          expires_at: '2026-12-25T09:00:00Z',
          my_response: 'pending',
        },
      },
    ]),
  );
  mocked.rooms.mockResolvedValue([
    roomItem({
      kind: 'circle',
      member_count: 3,
      others: [person(), person({ user_id: 'k', display_name: 'كريم' })],
    }),
  ]);
  await show();
  expect(await screen.findByTestId('home-hero-introduction')).toHaveTextContent(
    /Someone would like to say hello/,
  );
  await fireEvent.press(screen.getByRole('button', { name: 'See who' }));
  expect(mockRouter.push).toHaveBeenCalledWith('/introduction/intro-9');
  // The circle is still one tap away, smaller.
  expect(screen.getByTestId('home-circle-row')).toHaveTextContent('Circle · 3 people');
});

test('once you said hello, the hero says you are waiting for them', async () => {
  mocked.matching.mockResolvedValue(
    matching([
      {
        chosen: true,
        state: 'matched',
        introduction: {
          id: 'intro-9',
          format: 'partner',
          expires_at: '2026-12-25T09:00:00Z',
          my_response: 'accepted',
        },
      },
    ]),
  );
  await show();
  expect(await screen.findByTestId('home-hero-introduction')).toHaveTextContent(/You said hello/);
});

test('your partner is the hero when there is no introduction; the room opens from it', async () => {
  mocked.rooms.mockResolvedValue([roomItem()]);
  await show();
  expect(await screen.findByTestId('home-hero-partner')).toHaveTextContent(/You and .*Maya/);
  await fireEvent.press(screen.getByRole('button', { name: 'Open your room' }));
  expect(mockRouter.push).toHaveBeenCalledWith('/room/room-1');
});

test('a circle alone is the hero, with how many people are in it', async () => {
  mocked.rooms.mockResolvedValue([
    roomItem({
      id: 'room-c',
      kind: 'circle',
      member_count: 4,
      others: [person(), person({ user_id: 'b' }), person({ user_id: 'c' })],
    }),
  ]);
  await show();
  expect(await screen.findByTestId('home-hero-circle')).toHaveTextContent(/4 people in your circle/);
  await fireEvent.press(screen.getByRole('button', { name: 'Open the circle' }));
  expect(mockRouter.push).toHaveBeenCalledWith('/room/room-c');
});

test('looking: the hero says we are finding people and opens the finding screen', async () => {
  mocked.matching.mockResolvedValue(
    matching([{ format: 'circle', chosen: true, state: 'waiting', waiting_since: '2026-12-23T08:00:00Z' }]),
  );
  await show();
  expect(await screen.findByTestId('home-hero-looking')).toHaveTextContent(/Finding your people/);
  await fireEvent.press(screen.getByRole('button', { name: 'See where things are' }));
  expect(mockRouter.push).toHaveBeenCalledWith('/finding?format=circle');
});

test('paused: says nobody new is introduced, and offers Resume', async () => {
  mocked.matching.mockResolvedValue(matching([{ chosen: true, state: 'paused', paused_reason: 'self' }]));
  await show();
  expect(await screen.findByTestId('home-hero-paused')).toHaveTextContent(/Introductions are paused/);
  await fireEvent.press(screen.getByRole('button', { name: 'Resume' }));
  expect(mockRouter.push).toHaveBeenCalledWith('/finding?format=partner');
});

test('switched off for everyone: said plainly, with nothing to press', async () => {
  mocked.matching.mockResolvedValue(matching([], { available: false }));
  await show();
  expect(await screen.findByTestId('home-hero-unavailable')).toHaveTextContent(/resting/);
  expect(screen.queryByRole('button', { name: 'Start' })).toBeNull();
});

test('until the questions about you are answered, the hero asks for them first', async () => {
  mocked.questions.mockResolvedValue({ version: 1, questions: [], answers: [], ready_for_matching: false });
  await show();
  expect(await screen.findByTestId('home-hero-notReady')).toHaveTextContent(/A few questions first/);
  await fireEvent.press(screen.getByRole('button', { name: 'Answer them' }));
  expect(mockRouter.push).toHaveBeenCalledWith('/questions');
});

test('your hello, profile and campus are one tap away; paused matching is said plainly', async () => {
  mocked.campus.mockResolvedValue(MEMBER);
  mocked.settings.mockResolvedValue({ matching_paused: true } as Settings);
  mocked.hello.mockResolvedValue({ text: 'Hola, I bake bread' });
  await show();
  expect(await screen.findByTestId('home-campus')).toHaveTextContent(/Campus · Kestrel/);
  expect(await screen.findByTestId('home-paused')).toHaveTextContent(/Matching is paused/);
  expect(await screen.findByTestId('home-hello')).toHaveTextContent(/Hola, I bake bread/);
  await fireEvent.press(screen.getByTestId('home-hello'));
  expect(mockRouter.push).toHaveBeenLastCalledWith('/hello');
  await fireEvent.press(screen.getByRole('button', { name: 'Your profile' }));
  expect(mockRouter.push).toHaveBeenLastCalledWith('/profile');
});

test('without a name it still greets warmly', async () => {
  mocked.myProfile.mockResolvedValue({ ...PROFILE, display_name: null });
  await show();
  expect(await screen.findByTestId('home-greeting')).toHaveTextContent('Hi there');
});

test('a failed load offers a retry', async () => {
  mocked.myProfile.mockRejectedValueOnce(new Error('down'));
  await show();
  await fireEvent.press(await screen.findByRole('button', { name: 'Try again' }));
  await waitFor(() => expect(mocked.myProfile).toHaveBeenCalledTimes(2));
  expect(await screen.findByTestId('home-greeting')).toBeOnTheScreen();
});

test('Arabic: translated, with names isolated and Arabic plurals', async () => {
  await switchToArabic();
  mocked.rooms.mockResolvedValue([
    roomItem(),
    roomItem({
      id: 'room-c',
      kind: 'circle',
      member_count: 3,
      others: [person({ user_id: 'b' }), person({ user_id: 'c' })],
    }),
  ]);
  await show();
  expect(await screen.findByTestId('home-greeting')).toHaveTextContent('أهلًا \u2068Lina\u2069');
  expect(await screen.findByTestId('home-hero-partner')).toHaveTextContent('أنت و\u2068Maya\u2069', {
    exact: false,
  });
  expect(screen.getByTestId('home-circle-row')).toHaveTextContent('الحلقة · 3 أشخاص');
});

describe('a partner break (CIR-10)', () => {
  const OMAR = person({ user_id: 'omar', display_name: 'Omar' });

  test('an active partner is the hero; one on a break sits quieter below', async () => {
    mocked.matching.mockResolvedValue(
      matching([{ chosen: true, state: 'matched', room_for_another: false }]),
    );
    mocked.rooms.mockResolvedValue([
      roomItem({ id: 'room-o', others: [OMAR] }),
      roomItem({ on_break: true }),
    ]);
    await show();
    expect(await screen.findByTestId('home-hero-partner')).toHaveTextContent(
      /You and .*Omar.*Your room is open/,
    );
    expect(screen.getByTestId('home-partner-row-break-room-1')).toHaveTextContent(
      /Partner · .*Maya.* · on a break/,
    );
    expect(screen.queryByTestId('home-format-partner')).toBeNull(); // no place: nothing to search for
  });

  test('only a break: the hero says so calmly, and "Meet someone new" is offered', async () => {
    mocked.matching.mockResolvedValue(matching([{ chosen: true, state: 'matched', room_for_another: true }]));
    mocked.rooms.mockResolvedValue([roomItem({ on_break: true })]);
    await show();
    expect(await screen.findByTestId('home-hero-partner')).toHaveTextContent(
      /You’re on a break\. Your room stays open\./,
    );
    await fireEvent.press(screen.getByTestId('home-format-partner'));
    expect(mockRouter.push).toHaveBeenCalledWith('/finding?format=partner');
  });

  test('the partner’s break: their name, and nothing about anyone else', async () => {
    mocked.matching.mockResolvedValue(matching([{ chosen: true, state: 'matched', room_for_another: true }]));
    mocked.rooms.mockResolvedValue([roomItem({ partner_on_break: true })]);
    await show();
    expect(await screen.findByTestId('home-hero-partner')).toHaveTextContent(/Maya.* is taking a break/);
    expect(screen.queryByText(/(may|has|is) (meet|met|meeting)|only partner/i)).toBeNull();
  });

  test('looking during a break: the search is the hero, the partner a quiet row', async () => {
    mocked.matching.mockResolvedValue(matching([{ chosen: true, state: 'waiting', waiting_since: 't' }]));
    mocked.rooms.mockResolvedValue([roomItem({ on_break: true })]);
    await show();
    expect(await screen.findByTestId('home-hero-looking')).toBeOnTheScreen();
    expect(screen.getByTestId('home-partner-row-break-room-1')).toBeOnTheScreen();
  });

  test('at the active limit: retain every partnership, a calm line, and no search', async () => {
    mocked.matching.mockResolvedValue(
      matching([{ chosen: true, state: 'matched', room_for_another: false, at_cap: false }]),
    );
    mocked.rooms.mockResolvedValue(
      Array.from({ length: 6 }, (_, index) =>
        roomItem({
          id: `room-${index}`,
          others: [person({ user_id: `p${index}`, display_name: `P${index}` })],
          on_break: true,
        }),
      ),
    );
    await show();
    expect(await screen.findByTestId('home-limit')).toHaveTextContent(
      'You can have 1 active partner. Take a break or end a partnership to meet someone new.',
    );
    expect(screen.getAllByTestId(/^home-partner-row-break-/)).toHaveLength(5); // all six, one of them the hero
    expect(screen.queryByTestId('home-format-partner')).toBeNull();
  });

  test('Arabic: the quiet row and the hero use «استراحة»', async () => {
    await switchToArabic();
    mocked.matching.mockResolvedValue(
      matching([{ chosen: true, state: 'matched', room_for_another: false }]),
    );
    mocked.rooms.mockResolvedValue([
      roomItem({ id: 'room-o', others: [OMAR] }),
      roomItem({ partner_on_break: true }),
    ]);
    await show();
    expect(await screen.findByTestId('home-partner-row-break-room-1')).toHaveTextContent(/في استراحة/);
  });
});

test.each([2, 5, 8])('all %i partners get equal cards and a server limit', async (count) => {
  mocked.matching.mockResolvedValue(
    matching([{ chosen: true, state: 'matched', room_for_another: false }], {
      circle_limit: 2,
      partner_limit: count,
    }),
  );
  mocked.rooms.mockResolvedValue(
    Array.from({ length: count }, (_, i) =>
      roomItem({ id: 'partner' + i, others: [person({ display_name: 'أميرة الطويلة جدًا ' + i })] }),
    ),
  );
  await show();
  expect(await screen.findByTestId('home-partners')).toHaveTextContent('Your partners');
  expect(screen.getAllByTestId(/^partner-card-/)).toHaveLength(count);
  expect(screen.queryByTestId('home-hero-partner')).toBeNull();
  expect(screen.getByTestId('home-limit')).toHaveTextContent(
    'You can have ' + count + ' active partners. Take a break or end a partnership to meet someone new.',
  );
  expect(screen.queryByTestId('home-format-partner')).toBeNull();
});

test('the first search has only one entry point for the chosen partner format', async () => {
  mocked.matching.mockResolvedValue(matching([{ chosen: true }]));
  await show();
  expect(await screen.findByTestId('home-hero-meet')).toBeOnTheScreen();
  expect(screen.queryByTestId('home-format-partner')).toBeNull();
});

test('two circles have distinct room links and a server-driven limit', async () => {
  mocked.rooms.mockResolvedValue(
    ['a', 'b'].map((id, i) =>
      roomItem({
        id,
        kind: 'circle',
        member_count: 3,
        context: roomContext({
          kind: 'circle',
          language_code: 'en',
          circle_kind: i ? 'exchange' : 'same_language',
          second_language_code: i ? 'ar' : null,
        }),
      }),
    ),
  );
  mocked.matching.mockResolvedValue(
    matching([{ format: 'circle', chosen: true, state: 'matched', at_cap: true, room_for_another: false }]),
  );
  await show();
  expect(await screen.findByTestId('circle-card-a')).toHaveTextContent('English circle · 3 people');
  expect(screen.getByTestId('circle-card-b')).toHaveTextContent('English and Arabic exchange · 3 people');
  await fireEvent.press(screen.getByTestId('circle-card-b'));
  expect(mockRouter.push).toHaveBeenCalledWith('/room/b');
  expect(await screen.findByTestId('circle-max')).toHaveTextContent(
    'You have 2 circles, the most for now. Leave one to join another.',
  );
  expect(screen.queryByTestId('join-another-circle')).toBeNull();
});
