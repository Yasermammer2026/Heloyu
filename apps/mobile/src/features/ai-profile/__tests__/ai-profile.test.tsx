import '@/test-support/auth';
import { mockRouter } from '@/test-support/router';

import type { AiProfile } from '@heloyu/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import type { ReactElement, ReactNode } from 'react';

import { api } from '@/lib/api';
import { switchToArabic } from '@/test-support/rtl';

import { AiChoiceScreen, AiSuggestions } from '..';

jest.mock('@/lib/api', () => ({
  api: {
    aiProfile: jest.fn(),
    setAiProfileConsent: jest.fn(),
    removeSuggestion: jest.fn(),
    restoreSuggestion: jest.fn(),
  },
}));
const mocked = jest.mocked(api);

const NONE = { topics: [], communication: [], motivations: [], partner_preferences: [] };
const profile = (extra: Partial<AiProfile> = {}): AiProfile => ({
  consent: false,
  available: true,
  state: 'off',
  suggestions: NONE,
  removed: NONE,
  ...extra,
});
const READY = profile({
  consent: true,
  state: 'ready',
  suggestions: { ...NONE, topics: ['food', 'films'], partner_preferences: ['patient'] },
});

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: Infinity }, mutations: { retry: false } },
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
const show = (ui: ReactElement) => render(ui, { wrapper });

beforeEach(() => {
  for (const fn of Object.values(mocked)) fn.mockReset();
});

describe('the AI choice', () => {
  test('says what is sent, what never is and who reads it, with primary and quiet actions and no default', async () => {
    await show(<AiChoiceScreen mode="onboarding" />);
    expect(screen.getByText('How AI helps with introductions')).toBeOnTheScreen();
    expect(screen.getByTestId('ai-sent')).toHaveTextContent(/learning language, level and interests/);
    expect(screen.getByTestId('ai-never')).toHaveTextContent(/name, photo, e-mail, university/);
    // It never promises that nothing is kept (brief 4.2).
    expect(screen.getByTestId('ai-who')).toHaveTextContent(/up to 30 days/);
    expect(screen.getByText('About AI')).toBeOnTheScreen();
    expect(screen.getByTestId('ai-actions')).toHaveStyle({ flex: 1 });
    const yes = screen.getByTestId('ai-yes');
    const no = screen.getByTestId('ai-no');
    expect(yes).not.toBeSelected();
    expect(no).not.toBeSelected();
    expect(mocked.setAiProfileConsent).not.toHaveBeenCalled();
  });

  test('Continue acknowledges the notice before the first question', async () => {
    mocked.setAiProfileConsent.mockResolvedValue(profile({ consent: true, state: 'working' }));
    await show(<AiChoiceScreen mode="onboarding" />);
    await fireEvent.press(screen.getByTestId('ai-yes'));
    await waitFor(() => expect(mockRouter.push).toHaveBeenCalledWith('/onboarding/questions'));
    expect(mocked.setAiProfileConsent).toHaveBeenCalledWith(true);
  });

  test('Not now sends nothing; from settings it goes back', async () => {
    mocked.setAiProfileConsent.mockResolvedValue(profile());
    await show(<AiChoiceScreen mode="settings" />);
    await fireEvent.press(screen.getByTestId('ai-no'));
    await waitFor(() => expect(mockRouter.back).toHaveBeenCalled());
    expect(mocked.setAiProfileConsent).not.toHaveBeenCalled();
    expect(mockRouter.push).not.toHaveBeenCalled();
  });

  test('a failed save says so and stays on the page', async () => {
    mocked.setAiProfileConsent.mockRejectedValue(new Error('offline'));
    await show(<AiChoiceScreen mode="onboarding" />);
    await fireEvent.press(screen.getByTestId('ai-yes'));
    expect(await screen.findByTestId('ai-choice-failed')).toBeOnTheScreen();
    expect(screen.getByTestId('ai-yes')).toBeEnabled();
    expect(mockRouter.push).not.toHaveBeenCalled();
  });

  test('in Arabic', async () => {
    await switchToArabic();
    await show(<AiChoiceScreen mode="onboarding" />);
    expect(screen.getByText('كيف يساعدك الذكاء الاصطناعي في التعارف')).toBeOnTheScreen();
    expect(screen.getByText('عن الذكاء الاصطناعي')).toBeOnTheScreen();
    expect(screen.getByText('متابعة')).toBeOnTheScreen();
    expect(screen.getByText('ليس الآن')).toBeOnTheScreen();
  });
});

describe('suggestions in How we match you', () => {
  test('off: says the answers are used as they are and offers the choice', async () => {
    mocked.aiProfile.mockResolvedValue(profile());
    await show(<AiSuggestions />);
    expect(
      await screen.findByText('New introductions are off. Review the AI notice to start.'),
    ).toBeOnTheScreen();
    expect(screen.queryByTestId('ai-group-topics')).toBeNull();
    await fireEvent.press(screen.getByTestId('ai-turn-on'));
    expect(mockRouter.push).toHaveBeenCalledWith('/ai-help');
  });

  test.each([
    ['waiting', 'We’ll start once you’ve answered the questions.'],
    ['working', 'We’re still reading your answers.'],
    ['unavailable', 'AI is unavailable. We’ll retry and use your answers in the meantime.'],
  ] as const)('%s is said plainly', async (state, words) => {
    mocked.aiProfile.mockResolvedValue(profile({ consent: true, state }));
    await show(<AiSuggestions />);
    expect(await screen.findByText(words)).toBeOnTheScreen();
  });

  test('ready: each suggestion carries the AI mark and can be removed, with undo', async () => {
    // A stand-in server that remembers removals, like the real one.
    let current = READY;
    mocked.aiProfile.mockImplementation(async () => current);
    mocked.removeSuggestion.mockImplementation(async (category, value) => {
      current = {
        ...current,
        suggestions: {
          ...current.suggestions,
          [category]: current.suggestions[category].filter((v) => v !== value),
        },
        removed: { ...current.removed, [category]: [...current.removed[category], value] },
      };
    });
    mocked.restoreSuggestion.mockImplementation(async () => {
      current = READY;
    });
    await show(<AiSuggestions />);
    expect(await screen.findByLabelText('Suggested by AI: Films')).toBeOnTheScreen();
    expect(screen.getByLabelText('Suggested by AI: Patience')).toBeOnTheScreen();
    await fireEvent.press(screen.getByLabelText('Remove suggestion: Films'));
    expect(mocked.removeSuggestion).toHaveBeenCalledWith('topics', 'films');
    await waitFor(() => expect(screen.queryByTestId('ai-tag-topics-films')).toBeNull()); // no reload
    expect(screen.getByText('Suggestion removed. It won’t come back.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('ai-undo'));
    expect(mocked.restoreSuggestion).toHaveBeenCalledWith('topics', 'films');
    expect(await screen.findByTestId('ai-tag-topics-films')).toBeOnTheScreen();
  });

  test('a failed removal puts the suggestion back', async () => {
    mocked.aiProfile.mockResolvedValue(READY);
    mocked.removeSuggestion.mockRejectedValue(new Error('offline'));
    await show(<AiSuggestions />);
    await fireEvent.press(await screen.findByLabelText('Remove suggestion: Food'));
    expect(await screen.findByTestId('ai-tag-topics-food')).toBeOnTheScreen();
  });

  test('ready with nothing found still reassures', async () => {
    mocked.aiProfile.mockResolvedValue(profile({ consent: true, state: 'ready' }));
    await show(<AiSuggestions />);
    expect(
      await screen.findByText('No suggestions from your answers yet. Your answers work just as well.'),
    ).toBeOnTheScreen();
  });

  test('turning it off asks first, then deletes the suggestions', async () => {
    mocked.aiProfile.mockResolvedValue(READY);
    mocked.setAiProfileConsent.mockResolvedValue(profile());
    await show(<AiSuggestions />);
    await fireEvent.press(await screen.findByTestId('ai-turn-off'));
    expect(
      screen.getByText(
        'This cancels open introductions and removes tags and profile drafts. Existing rooms stay.',
      ),
    ).toBeOnTheScreen();
    expect(mocked.setAiProfileConsent).not.toHaveBeenCalled();
    await fireEvent.press(screen.getByTestId('ai-turn-off-dialog-confirm'));
    await waitFor(() => expect(mocked.setAiProfileConsent).toHaveBeenCalledWith(false));
    expect(
      await screen.findByText('New introductions are off. Review the AI notice to start.'),
    ).toBeOnTheScreen();
    expect(screen.queryByTestId('ai-group-topics')).toBeNull();
  });

  test('if the AI part cannot load, nothing is shown and the answers stand alone', async () => {
    mocked.aiProfile.mockRejectedValue(new Error('down'));
    await show(<AiSuggestions />);
    await waitFor(() => expect(mocked.aiProfile).toHaveBeenCalled());
    expect(screen.queryByTestId('ai-section')).toBeNull();
  });

  test('in Arabic the tags are translated', async () => {
    await switchToArabic();
    mocked.aiProfile.mockResolvedValue(READY);
    await show(<AiSuggestions />);
    expect(await screen.findByText('الأفلام')).toBeOnTheScreen();
    expect(screen.getByText('مواضيع قد تستمتع بها')).toBeOnTheScreen();
  });
});
