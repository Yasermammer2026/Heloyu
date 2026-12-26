import { Keyboard } from 'react-native';
import { session } from '@/test-support/auth';
import { mockRouter } from '@/test-support/router';

import { ApiError, type CatalogueLanguage, type Onboarding } from '@heloyu/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react-native';
import type { ReactElement, ReactNode } from 'react';
import { I18nManager } from 'react-native';

import { resetSessionForTests, startSession, useSession } from '@/features/auth/session';
import { api } from '@/lib/api';
import { switchToArabic } from '@/test-support/rtl';

import { LanguagesScreen, PromiseScreen, RhythmScreen, YouScreen } from '..';

jest.mock('@/lib/api', () => ({
  api: {
    campus: jest.fn(),
    onboarding: jest.fn(),
    searchLanguages: jest.fn(),
    putLanguages: jest.fn(),
    putProfile: jest.fn(),
    putPreferences: jest.fn(),
    agreeOnboarding: jest.fn(),
    joinWaitlist: jest.fn(),
    interests: jest.fn(),
    countries: jest.fn(),
    legal: jest.fn(),
  },
}));
jest.mock('expo-localization', () => ({
  ...jest.requireActual<object>('expo-localization'),
  getCalendars: () => [{ timeZone: 'Europe/Dublin' }],
}));

const mocked = jest.mocked(api);

function lang(
  code: string,
  name: string,
  native: string,
  extra: Partial<CatalogueLanguage> = {},
): CatalogueLanguage {
  return {
    code,
    name,
    native_name: native,
    script: 'Latn',
    direction: 'ltr',
    parent_code: null,
    matching_status: 'waitlist',
    ui_localized: false,
    ai_supported: false,
    level_scale: 'cefr',
    ...extra,
  };
}
const AR = lang('ar', 'Arabic', 'عربي', {
  script: 'Arab',
  direction: 'rtl',
  matching_status: 'open',
  ui_localized: true,
});
const ARZ = lang('arz', 'Egyptian Arabic', 'مصري', { script: 'Arab', direction: 'rtl', parent_code: 'ar' });
const EN = lang('en', 'English', 'English', { matching_status: 'open', ui_localized: true });
const CATALOGUE = [
  EN,
  AR,
  ARZ,
  lang('es', 'Spanish', 'Español'),
  lang('fr', 'French', 'Français'),
  lang('de', 'German', 'Deutsch'),
  lang('ru', 'Russian', 'Русский'),
  lang('tr', 'Turkish', 'Türkçe'),
];

function state(overrides: Partial<Onboarding> = {}): Onboarding {
  return {
    step: 'languages',
    languages: { targets: [], spoken: [] },
    profile: {
      display_name: null,
      home_region: null,
      home_country: null,
      days: null,
      three_words: null,
      gender: null,
    },
    preferences: null,
    spark: false,
    ...overrides,
  };
}
const withTarget = (extra: Partial<Onboarding> = {}) =>
  state({
    step: 'you',
    languages: { targets: [{ language: AR, level: 'b1', active: true }], spoken: [EN] },
    ...extra,
  });

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: Infinity },
      mutations: { retry: false, gcTime: Infinity },
    },
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
const show = (ui: ReactElement) => render(ui, { wrapper });

beforeEach(async () => {
  resetSessionForTests();
  for (const fn of Object.values(mocked)) fn.mockReset();
  mockRouter.push.mockReset();
  mockRouter.replace.mockReset();
  mockRouter.back.mockReset();
  await startSession(session());
  mocked.campus.mockResolvedValue({ membership: null, invite: null });
  mocked.onboarding.mockResolvedValue(state());
  mocked.searchLanguages.mockImplementation(async ({ q = '' } = {}) => ({
    items: q
      ? CATALOGUE.filter((l) => `${l.name} ${l.native_name}`.toLowerCase().includes(q.toLowerCase()))
      : CATALOGUE,
    next_offset: null,
  }));
  mocked.putLanguages.mockResolvedValue(withTarget());
  mocked.putProfile.mockResolvedValue(withTarget({ step: 'rhythm' }));
  mocked.putPreferences.mockResolvedValue(withTarget({ step: 'promise' }));
  mocked.interests.mockResolvedValue(
    ['food', 'family', 'philosophy', 'books', 'music', 'football', 'travel', 'film', 'sport', 'art'].map(
      (code) => ({
        code,
        name: code[0]?.toUpperCase() + code.slice(1),
      }),
    ),
  );
  mocked.countries.mockResolvedValue([
    { code: 'EG', name: 'Egypt' },
    { code: 'IE', name: 'Ireland' },
  ]);
  mocked.legal.mockImplementation(async (kind, locale) => ({
    kind,
    version: 'draft-2026-12',
    locale,
    title: 'Community rules (draft)',
    body: 'Two yeses, every time.',
    is_draft: true,
  }));
});

// --- p. 4 languages ------------------------------------------------------------------------------
describe('languages (V3 p. 4)', () => {
  test('choosing a language, a level and spoken languages saves them and moves on', async () => {
    await show(<LanguagesScreen />);
    await fireEvent.press(await screen.findByRole('radio', { name: 'عربي, Arabic' }));
    expect(screen.getByTestId('level-name')).toHaveTextContent('I get by');
    await fireEvent.press(screen.getByRole('radio', { name: 'C1, I’m fluent' }));
    expect(screen.getByTestId('level-name')).toHaveTextContent('I’m fluent');
    expect(screen.getByRole('button', { name: 'Remove English' })).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('spoken-level-en-native'));
    await fireEvent.press(screen.getByTestId('languages-next'));
    await waitFor(() => expect(mockRouter.push).toHaveBeenCalledWith('/onboarding/you'));
    expect(mocked.putLanguages).toHaveBeenCalledWith({
      targets: [{ code: 'ar', level: 'c1' }],
      active: 'ar',
      spoken: ['en'],
      spoken_levels: { en: 'native' },
    });
    expect(mocked.joinWaitlist).not.toHaveBeenCalled();
  });

  // Regression (brief §5.8): "Egyptian Arabic" was cut to "Egyptian Ara…" on a third-width card.
  test('language names on the cards wrap instead of being cut off', async () => {
    await show(<LanguagesScreen />);
    const card = await screen.findByTestId('language-card-arz');
    for (const name of ['Egyptian Arabic', 'مصري']) {
      const text = within(card).getByText(name);
      expect(text.props.numberOfLines).not.toBe(1);
      expect(text.props.adjustsFontSizeToFit).toBeFalsy();
    }
  });

  test('a waiting-list language explains itself and joins the list only with permission', async () => {
    await show(<LanguagesScreen />);
    await fireEvent.press(await screen.findByRole('radio', { name: 'مصري, Egyptian Arabic' }));
    expect(screen.getByTestId('waitlist-note')).toHaveTextContent(/Not many people speak Egyptian Arabic/);
    await fireEvent.press(screen.getByRole('radio', { name: 'Not sure yet' }));
    await fireEvent.press(screen.getByTestId('languages-next'));
    expect(screen.getByText('Choose a level for every language you speak.')).toBeOnTheScreen();
    expect(mocked.putLanguages).not.toHaveBeenCalled();
    await fireEvent.press(screen.getByTestId('spoken-level-en-native'));
    await fireEvent.press(screen.getByTestId('waitlist-consent'));
    await fireEvent.press(screen.getByTestId('languages-next'));
    await waitFor(() =>
      expect(mocked.joinWaitlist).toHaveBeenCalledWith('arz', 'partner', {
        level: 'unknown',
        offered_language: 'en',
        contact_consent: true,
      }),
    );
    expect(mockRouter.push).toHaveBeenCalledWith('/onboarding/you');
  });

  test('nothing is saved without a language to speak and one spoken', async () => {
    await show(<LanguagesScreen />);
    await screen.findByRole('radio', { name: 'عربي, Arabic' });
    await fireEvent.press(screen.getByRole('button', { name: 'Remove English' }));
    await fireEvent.press(screen.getByTestId('languages-next'));
    expect(screen.getByText('Choose the language you want to speak.')).toBeOnTheScreen();
    expect(screen.getByText('Add at least one language you speak.')).toBeOnTheScreen();
    expect(mocked.putLanguages).not.toHaveBeenCalled();
  });

  test('search finds languages beyond the cards, and spoken languages are added from a sheet', async () => {
    await show(<LanguagesScreen />);
    await screen.findByRole('radio', { name: 'عربي, Arabic' });
    await fireEvent.changeText(screen.getByLabelText('Search languages'), 'türk');
    await fireEvent.press(await screen.findByTestId('language-result-tr'));
    expect(screen.getByRole('radio', { name: 'Türkçe, Turkish' })).toBeChecked();

    await fireEvent.press(screen.getByRole('button', { name: 'Add a language you speak' }));
    await fireEvent.changeText(screen.getAllByLabelText('Search languages').at(-1)!, 'fran');
    await fireEvent.press(await screen.findByTestId('language-result-fr'));
    expect(screen.getByRole('button', { name: 'Remove French' })).toBeOnTheScreen();
  });

  test('a search with no match says so', async () => {
    await show(<LanguagesScreen />);
    await screen.findByRole('radio', { name: 'عربي, Arabic' });
    await fireEvent.changeText(screen.getByLabelText('Search languages'), 'klingon');
    expect(await screen.findByText('No language called “klingon” yet.')).toBeOnTheScreen();
  });

  test('saved answers come back when returning to the step', async () => {
    mocked.onboarding.mockResolvedValue(
      state({ languages: { targets: [{ language: AR, level: 'a2', active: true }], spoken: [EN] } }),
    );
    await show(<LanguagesScreen />);
    expect(await screen.findByRole('radio', { name: 'عربي, Arabic' })).toBeChecked();
    expect(screen.getByTestId('level-name')).toHaveTextContent('A few words');
  });

  test('a failed save stays on the step and says why', async () => {
    mocked.putLanguages.mockRejectedValue(new ApiError(0, 'network_error', 'x'));
    await show(<LanguagesScreen />);
    await fireEvent.press(await screen.findByRole('radio', { name: 'عربي, Arabic' }));
    await fireEvent.press(screen.getByTestId('spoken-level-en-native'));
    await fireEvent.press(screen.getByTestId('languages-next'));
    expect(await screen.findByTestId('onboarding-error')).toHaveTextContent(
      'You’re offline. Check your connection.',
    );
    expect(mockRouter.push).not.toHaveBeenCalled();
  });

  test('in Arabic the cards start with English, the text is Arabic and the layout mirrors', async () => {
    await switchToArabic();
    await show(<LanguagesScreen />);
    expect(await screen.findByText('أريد أن أتحدث…')).toBeOnTheScreen();
    // The catalogue loads separately from the heading: wait for the cards themselves.
    const cards = (await screen.findAllByRole('radio')).filter((node) =>
      node.props.testID?.startsWith('language-card-'),
    );
    expect(cards[0]?.props.testID).toBe('language-card-en');
    expect(I18nManager.isRTL).toBe(true);
    expect(screen.getByRole('button', { name: 'إزالة Arabic' })).toBeOnTheScreen(); // Arabic spoken by default
    expect(screen.getByTestId('spoken-level-ar-native')).toHaveTextContent('لغتي الأم');
  });

  test('a load failure offers a retry', async () => {
    mocked.onboarding.mockRejectedValueOnce(new ApiError(500, 'internal_error', 'x'));
    await show(<LanguagesScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Try again' }));
    expect(await screen.findByText('I want to speak…')).toBeOnTheScreen();
  });
});

// --- p. 5 you ------------------------------------------------------------------------------------
describe('you (V3 p. 5)', () => {
  test('the answer composer takes the available footer width', async () => {
    mocked.onboarding.mockResolvedValue(withTarget());
    await show(<YouScreen />);
    expect(await screen.findByTestId('you-composer')).toHaveStyle({ flex: 1 });
  });
  async function say(text: string) {
    await fireEvent.changeText(screen.getByTestId('you-input'), text);
    await fireEvent.press(screen.getByRole('button', { name: 'Send' }));
  }

  test('asks one question at a time; name and country are required; saves and moves on', async () => {
    mocked.onboarding.mockResolvedValue(withTarget());
    await show(<YouScreen />);
    expect(await screen.findByText('What should people call you?')).toBeOnTheScreen();
    expect(screen.queryByRole('button', { name: 'Skip' })).toBeNull();
    await say('   ');
    expect(screen.getByText('Tell us what to call you.')).toBeOnTheScreen();
    const dismiss = jest.spyOn(Keyboard, 'dismiss');
    await say('Lina');
    expect(dismiss).toHaveBeenCalled();
    dismiss.mockRestore();
    expect(screen.getByText(/^Where’s home\?/)).toBeOnTheScreen();
    await say('');
    expect(mocked.putProfile).not.toHaveBeenCalled();
    await fireEvent.press(screen.getByTestId('you-country'));
    await fireEvent.press(await screen.findByTestId('country-IE'));
    await say('Dublin');
    await fireEvent.press(screen.getByRole('button', { name: 'Skip' }));
    expect(screen.queryByText(/^Why Arabic/)).toBeNull();
    await fireEvent.press(screen.getByRole('button', { name: 'Skip' }));
    expect(screen.getByText('Only people you meet')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('you-done'));
    await waitFor(() => expect(mockRouter.push).toHaveBeenCalledWith('/onboarding/rhythm'));
    expect(mocked.putProfile).toHaveBeenCalledWith({
      display_name: 'Lina',
      home_country: 'IE',
      home_region: 'Dublin',
      days: null,
      three_words: null,
    });
  });

  test('an answer can be edited by tapping it', async () => {
    mocked.onboarding.mockResolvedValue(
      withTarget({
        profile: { ...state().profile, home_country: 'IE', display_name: 'Lina', home_region: 'Dublin' },
      }),
    );
    await show(<YouScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Edit your answer: Ireland · Dublin' }));
    expect(screen.getByTestId('you-input')).toHaveDisplayValue('Dublin');
    await say('Cork');
    await fireEvent.press(screen.getByTestId('you-done'));
    await waitFor(() =>
      expect(mocked.putProfile).toHaveBeenCalledWith(expect.objectContaining({ home_region: 'Cork' })),
    );
  });

  test('a field the server refuses reopens that question with the reason', async () => {
    mocked.onboarding.mockResolvedValue(
      withTarget({ profile: { ...state().profile, home_country: 'IE', display_name: 'Lina' } }),
    );
    mocked.putProfile.mockRejectedValue(
      new ApiError(422, 'validation_failed', 'x', { fields: { display_name: ['hidden_characters'] } }),
    );
    await show(<YouScreen />);
    await fireEvent.press(await screen.findByTestId('you-done'));
    expect(await screen.findByText('Remove hidden or special characters.')).toBeOnTheScreen();
    expect(screen.getByTestId('you-input')).toHaveDisplayValue('Lina');
  });

  test('the language pill names the level, or "Not sure yet", and keeps the native name separate', async () => {
    mocked.onboarding.mockResolvedValue(
      withTarget({
        languages: { targets: [{ language: ARZ, level: 'unknown', active: true }], spoken: [EN] },
      }),
    );
    await show(<YouScreen />);
    expect(
      await screen.findByRole('button', { name: 'Egyptian Arabic · Not sure yet. Change' }),
    ).toBeOnTheScreen();
    expect(screen.getByText('Egyptian Arabic · Not sure yet')).toBeOnTheScreen();
    expect(screen.queryByText(/—/)).toBeNull();
  });

  test('the language pill goes back to change the language', async () => {
    mocked.onboarding.mockResolvedValue(withTarget());
    await show(<YouScreen />);
    await fireEvent.press(await screen.findByTestId('you-change-language'));
    expect(mockRouter.back).toHaveBeenCalled();
  });
});

// --- p. 6 rhythm ---------------------------------------------------------------------------------
describe('rhythm (V3 p. 6)', () => {
  test('defaults plus chosen topics save with the device time zone', async () => {
    mocked.onboarding.mockResolvedValue(withTarget({ step: 'rhythm' }));
    await show(<RhythmScreen />);
    await fireEvent.press(await screen.findByRole('checkbox', { name: 'Food' }));
    expect(screen.queryByRole('checkbox', { name: 'Art' })).toBeNull();
    await fireEvent.press(screen.getByTestId('rhythm-more'));
    await fireEvent.press(screen.getByRole('checkbox', { name: 'Art' }));
    await fireEvent.press(screen.getByRole('checkbox', { name: 'Evenings' }));
    await fireEvent.press(screen.getByRole('radio', { name: 'Rather not say' }));
    await fireEvent.press(screen.getByTestId('rhythm-next'));
    // The promise precedes all smart questions.
    await waitFor(() => expect(mockRouter.push).toHaveBeenCalledWith('/onboarding/promise'));
    expect(mocked.putPreferences).toHaveBeenCalledWith({
      interests: ['food', 'art'],
      modes: ['text'],
      formats: ['partner'],
      usually_free: ['evenings'],
      comfortable_with: 'anyone',
      gender: 'prefer_not',
      scope: 'world',
      timezone: 'Europe/Dublin',
    });
  });

  test('at least one way to talk and one format are needed', async () => {
    mocked.onboarding.mockResolvedValue(withTarget({ step: 'rhythm' }));
    await show(<RhythmScreen />);
    await fireEvent.press(await screen.findByTestId('way-text'));
    await fireEvent.press(screen.getByTestId('rhythm-next'));
    expect(screen.getByTestId('rhythm-problem')).toHaveTextContent('Choose at least one way to talk.');
    await fireEvent.press(screen.getByTestId('way-voice'));
    await fireEvent.press(screen.getByTestId('way-partner'));
    await fireEvent.press(screen.getByTestId('rhythm-next'));
    expect(screen.getByTestId('rhythm-problem')).toHaveTextContent('Choose Partner, Circle or both.');
    expect(mocked.putPreferences).not.toHaveBeenCalled();
  });

  test('Campus explains it needs a verified university and stays unselected', async () => {
    mocked.onboarding.mockResolvedValue(withTarget({ step: 'rhythm' }));
    await show(<RhythmScreen />);
    await fireEvent.press(await screen.findByRole('radio', { name: 'Campus' }));
    expect(screen.getByText('Campus needs your uni email')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('campus-ok'));
    expect(screen.getByRole('radio', { name: 'World' })).toBeChecked();
  });

  test('Country uses the saved home without asking a second time', async () => {
    mocked.onboarding.mockResolvedValue(
      withTarget({ step: 'rhythm', profile: { ...state().profile, home_country: 'IE' } }),
    );
    await show(<RhythmScreen />);
    await fireEvent.press(await screen.findByRole('radio', { name: 'Country' }));
    expect(screen.queryByTestId('country-sheet')).toBeNull();
    await fireEvent.press(await screen.findByRole('checkbox', { name: 'Food' }));
    await fireEvent.press(screen.getByRole('radio', { name: 'Woman' }));
    await fireEvent.press(screen.getByTestId('rhythm-next'));
    await waitFor(() =>
      expect(mocked.putPreferences).toHaveBeenCalledWith(expect.objectContaining({ scope: 'country' })),
    );
    expect(mocked.putPreferences.mock.calls[0]?.[0]).not.toHaveProperty('home_country');
  });
  // Regression (brief §2.1): gender was asked only for Women or Men and cleared for Anyone, so a woman who
  // chose Anyone could never meet someone who chose Women.
  test('gender is offered to everyone, says why, and is kept with Anyone', async () => {
    mocked.onboarding.mockResolvedValue(withTarget({ step: 'rhythm' }));
    await show(<RhythmScreen />);
    expect(await screen.findByText('Your rhythm')).toBeOnTheScreen();
    expect(screen.getByText('And you?')).toBeOnTheScreen();
    expect(
      screen.getByText('Only used so people can choose who they feel comfortable with. Never shown.'),
    ).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('rhythm-next'));
    expect(screen.getByText('Choose at least one interest.')).toBeOnTheScreen();
    await fireEvent.press(await screen.findByRole('checkbox', { name: 'Food' }));
    await fireEvent.press(screen.getByTestId('rhythm-next'));
    expect(mocked.putPreferences).not.toHaveBeenCalled();
    expect(screen.getByRole('radio', { name: 'Rather not say' })).not.toBeChecked();
    await fireEvent.press(screen.getByRole('radio', { name: 'Rather not say' }));
    expect(screen.getByRole('radio', { name: 'Rather not say' })).toBeChecked();
    expect(
      screen.getByText('People who chose only women or only men won’t be introduced to you.'),
    ).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('radio', { name: 'Woman' }));
    expect(
      screen.queryByText('People who chose only women or only men won’t be introduced to you.'),
    ).toBeNull();
    await fireEvent.press(screen.getByTestId('rhythm-next'));
    await waitFor(() =>
      expect(mocked.putPreferences).toHaveBeenLastCalledWith(
        expect.objectContaining({ comfortable_with: 'anyone', gender: 'woman' }),
      ),
    );
    await fireEvent.press(screen.getByRole('radio', { name: 'Men' }));
    await fireEvent.press(screen.getByRole('radio', { name: 'Rather not say' }));
    await fireEvent.press(screen.getByTestId('rhythm-next'));
    await waitFor(() =>
      expect(mocked.putPreferences).toHaveBeenLastCalledWith(
        expect.objectContaining({ comfortable_with: 'men', gender: 'prefer_not' }),
      ),
    );
  });

  test('a saved gender comes back even with Anyone', async () => {
    const state = withTarget({ step: 'rhythm' });
    mocked.onboarding.mockResolvedValue({ ...state, profile: { ...state.profile, gender: 'prefer_not' } });
    await show(<RhythmScreen />);
    expect(await screen.findByRole('radio', { name: 'Rather not say' })).toBeChecked();
  });

  test.each(['campus', 'students'] as const)(
    'saved %s never becomes World during membership loading',
    async (scope) => {
      mocked.campus.mockImplementationOnce(() => new Promise(() => {}));
      mocked.onboarding.mockResolvedValue(
        withTarget({
          step: 'promise',
          preferences: {
            interests: ['books'],
            modes: ['voice'],
            formats: ['circle'],
            usually_free: ['weekends'],
            comfortable_with: 'anyone',
            scope,
            timezone: 'Africa/Cairo',
            frequency: null,
          },
        }),
      );
      await show(<RhythmScreen />);
      expect(await screen.findByRole('checkbox', { name: 'Books' })).toBeChecked();
      expect(
        screen.getByRole('radio', { name: scope === 'campus' ? 'Campus' : 'University students' }),
      ).toBeChecked();
      expect(screen.getByRole('radio', { name: 'World' })).not.toBeChecked();
      expect(screen.getByTestId('rhythm-next')).toBeDisabled();
      await fireEvent.press(screen.getByTestId('rhythm-next'));
      expect(mocked.putPreferences).not.toHaveBeenCalled();
    },
  );
});

// --- p. 7 promise --------------------------------------------------------------------------------
describe('promise (V3 p. 7)', () => {
  test('entering records the notice and opens questions without activation', async () => {
    mocked.onboarding.mockResolvedValue(withTarget({ step: 'promise' }));
    mocked.agreeOnboarding.mockResolvedValue(withTarget({ step: 'questions' }));
    await show(<PromiseScreen />);
    expect(await screen.findByText('Invisible until you’re matched')).toBeOnTheScreen();
    await waitFor(() => expect(screen.getByTestId('promise-enter')).toBeEnabled());
    expect(screen.queryByTestId('promise-adult')).toBeNull();
    await fireEvent.press(screen.getByTestId('promise-enter'));
    await waitFor(() => expect(mockRouter.replace).toHaveBeenCalledWith('/onboarding/questions'));
    expect(mocked.agreeOnboarding).toHaveBeenCalledWith({
      community_rules_version: 'draft-2026-12',
      notice_version: 'introductions-3',
    });
    expect(useSession.getState().account?.status).toBe('onboarding');
  });

  test.each(['en', 'ar'])(
    'one accessible agreement with processing details and no Spark control in %s',
    async (locale) => {
      if (locale === 'ar') await switchToArabic();
      await show(<PromiseScreen />);
      expect(await screen.findByTestId('promise-notice')).toHaveTextContent(
        locale === 'ar'
          ? 'يستخدم هيلويو ذكاءً اصطناعيًا من OpenAI لقراءة إجاباتك وكتابة أسئلتك وصفحة تعريفك.'
          : 'Heloyu uses AI from OpenAI to read your answers and write your questions and profile page.',
      );
      expect(screen.queryByRole('switch')).toBeNull();
      expect(screen.queryByTestId('ai-no')).toBeNull();
      expect(
        screen.getByRole('button', { name: locale === 'ar' ? 'أوافق وأكمل' : 'Agree and continue' }),
      ).toBeOnTheScreen();
      await fireEvent.press(screen.getByRole('button', { name: locale === 'ar' ? 'التفاصيل' : 'Details' }));
      for (const id of ['ai-sent', 'ai-never', 'ai-who'])
        expect(await screen.findByTestId(id)).toBeOnTheScreen();
      expect(mocked.agreeOnboarding).not.toHaveBeenCalled();
    },
  );

  test('the rules open in a sheet, and a failure keeps the person here', async () => {
    mocked.onboarding.mockResolvedValue(withTarget({ step: 'promise' }));
    mocked.agreeOnboarding.mockRejectedValue(new ApiError(409, 'legal_version_outdated', 'x'));
    await show(<PromiseScreen />);
    await fireEvent.press(await screen.findByTestId('promise-rules'));
    expect(await screen.findByText('Two yeses, every time.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('promise-enter'));
    expect(await screen.findByTestId('onboarding-error')).toHaveTextContent(
      'The terms changed. Please review them again.',
    );
    expect(screen.queryByTestId('promise-adult')).toBeNull();
    expect(mockRouter.replace).not.toHaveBeenCalled();
  });
});

test.each(['en', 'ar'])('university students requires current membership in %s', async (locale) => {
  if (locale === 'ar') await switchToArabic();
  mocked.campus.mockResolvedValue({ membership: null, invite: null });
  mocked.onboarding.mockResolvedValue(withTarget({ step: 'rhythm' }));
  await show(<RhythmScreen />);
  await fireEvent.press(
    await screen.findByRole('radio', { name: locale === 'ar' ? /^طلاب الجامعات/ : /^University students/ }),
  );
  expect(await screen.findByTestId('campus-verify')).toBeOnTheScreen();
  expect(mocked.putPreferences).not.toHaveBeenCalled();
});

test.each(['en', 'ar'])('current members can select students in %s', async (locale) => {
  if (locale === 'ar') await switchToArabic();
  mocked.campus.mockResolvedValue({
    membership: {
      university: { id: 'u', name: 'Kestrel University', short_name: 'Kestrel', city: null, country: 'IE' },
      status: 'active',
      verified_at: '2026-12-20T10:00:00Z',
      expires_at: '2027-12-20T10:00:00Z',
    },
    invite: null,
  });
  mocked.onboarding.mockResolvedValue(withTarget({ step: 'rhythm' }));
  await show(<RhythmScreen />);
  await fireEvent.press(
    await screen.findByRole('radio', { name: locale === 'ar' ? /^طلاب الجامعات/ : /^University students/ }),
  );
  await fireEvent.press(await screen.findByRole('checkbox', { name: 'Food' }));
  await fireEvent.press(screen.getByRole('radio', { name: locale === 'ar' ? 'امرأة' : 'Woman' }));
  await fireEvent.press(screen.getByTestId('rhythm-next'));
  await waitFor(() =>
    expect(mocked.putPreferences).toHaveBeenCalledWith(expect.objectContaining({ scope: 'students' })),
  );
});
