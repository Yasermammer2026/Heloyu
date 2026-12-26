import { account, mockStore, session } from '@/test-support/auth';
import { mockRouter } from '@/test-support/router';

import { ApiError, type Answer, type QuestionCode, type Questions } from '@heloyu/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import Storage from 'expo-sqlite/kv-store';
import type { ReactElement, ReactNode } from 'react';

import { endSession, resetSessionForTests, startSession } from '@/features/auth/session';
import { api } from '@/lib/api';
import { switchToArabic } from '@/test-support/rtl';

import { HowWeMatchScreen, QuestionsScreen, prepareOwnerPage, QUESTIONS_KEY } from '..';

jest.mock('@/lib/api', () => ({
  api: {
    completeOnboarding: jest.fn(),
    matching: jest.fn(),
    questions: jest.fn(),
    profilePage: jest.fn(),
    prepareQuestion: jest.fn(),
    saveAnswer: jest.fn(),
    removeAnswer: jest.fn(),
    signOut: jest.fn(),
    aiProfile: jest.fn(),
  },
}));
const mocked = jest.mocked(api);

const TEXT = { kind: 'text' as const, choices: [], max_choices: 1, max_chars: 280 };
const CATALOGUE: Questions['questions'] = [
  { code: 'about_you', ...TEXT },
  {
    code: 'talk_style',
    kind: 'choice',
    choices: ['listener', 'balanced', 'talker'],
    max_choices: 1,
    max_chars: 280,
  },
  { code: 'enjoy_talking', ...TEXT },
  { code: 'partner_qualities', ...TEXT },
  {
    code: 'motivation',
    prompt: 'Why Arabic?',
    kind: 'multi',
    choices: ['travel', 'family', 'work', 'study', 'culture', 'friends', 'heritage', 'fun'],
    max_choices: 3,
    max_chars: 280,
  },
  {
    code: 'frequency',
    kind: 'choice',
    choices: ['weekly', 'few_times_a_week', 'daily'],
    max_choices: 1,
    max_chars: 280,
  },
];

const answer = (question: QuestionCode, extra: Partial<Answer> = {}): Answer => ({
  question,
  state: 'answered',
  text: null,
  choices: [],
  revision: 1,
  ...extra,
});

const questions = (answers: Answer[] = [], ready = false): Questions => ({
  version: 1,
  questions: CATALOGUE,
  answers,
  ready_for_matching: ready,
});

const ALL: Answer[] = [
  answer('about_you', { text: 'Quiet at first' }),
  answer('talk_style', { choices: ['listener'] }),
  answer('enjoy_talking', { text: 'Old films' }),
  answer('partner_qualities', { state: 'not_sure' }),
  answer('motivation', { choices: ['family', 'travel'] }),
  answer('frequency', { choices: ['weekly'], revision: 0 }),
];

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
  mockStore.clear();
  for (const fn of Object.values(mocked)) fn.mockReset();
  for (const key of Storage.getAllKeysSync()) Storage.removeItemSync(key);
  await startSession(session());
  server = [];
  ready = false;
  const none = { topics: [], communication: [], motivations: [], partner_preferences: [] };
  mocked.aiProfile.mockResolvedValue({
    consent: false,
    available: true,
    state: 'off',
    suggestions: none,
    removed: none,
  });
  // A tiny stand-in for the API: it remembers what was saved, like the real server.
  mocked.matching.mockResolvedValue({
    circle_limit: 2,
    partner_limit: 3,
    available: true,
    ready: true,
    formats: [],
  });
  mocked.questions.mockImplementation(async () => questions(server, ready));
  mocked.saveAnswer.mockImplementation(async (code, body) => {
    const saved = answer(code, {
      state: body.state,
      text: body.text ?? null,
      choices: body.choices ?? [],
      revision: body.revision + 1,
    });
    server = [...server.filter((item) => item.question !== code), saved];
    return saved;
  });
});

/** Answers the fake server holds, and whether it reports the person ready. */
let server: Answer[] = [];
let ready = false;
const serve = (answers: Answer[], isReady = false) => {
  server = answers;
  ready = isReady;
};

afterEach(() => jest.useRealTimers());

describe('the questions flow', () => {
  test('first time: explains who sees the answers, then one question at a time with examples', async () => {
    await show(<QuestionsScreen mode="onboarding" />);
    expect(await screen.findByText('A few questions about you')).toBeOnTheScreen();
    expect(screen.getByText(/Only you see them.*OpenAI reads/)).toBeOnTheScreen();
    expect(
      screen.getByText('Please leave out contact details, and anything about health or religion.'),
    ).toBeOnTheScreen();
    expect(screen.getByText(/AI reading is required for new introductions/)).toBeOnTheScreen();
    expect(
      screen.getByRole('header', { name: 'When you meet someone, how do you break the ice?' }),
    ).toBeOnTheScreen();
    expect(screen.getByRole('progressbar', { name: 'Question 1 of 6' })).toBeOnTheScreen();
    expect(screen.getAllByTestId('question-example')).toHaveLength(3);
    // An example starts the answer; the person can edit it.
    await fireEvent.press(screen.getByText('Calm, I like slow conversations'));
    expect(screen.getByTestId('question-text')).toHaveDisplayValue('Calm, I like slow conversations');
    await fireEvent.press(screen.getByTestId('question-next'));
    await waitFor(() =>
      expect(mocked.saveAnswer).toHaveBeenCalledWith('about_you', {
        state: 'answered',
        text: 'Calm, I like slow conversations',
        revision: 0,
      }),
    );
    // The next question, with the previous answer above it as a quieter bubble.
    expect(
      await screen.findByRole('header', { name: 'In a conversation, you’re more of a…' }),
    ).toBeOnTheScreen();
    expect(screen.getByTestId('questions-previous')).toHaveTextContent(/Calm, I like slow conversations/);
    expect(screen.queryByTestId('questions-intro')).toBeNull();
  });

  test('“Not sure yet” is one tap and moves on; an empty answer asks for words or “Not sure yet”', async () => {
    await show(<QuestionsScreen mode="onboarding" />);
    await fireEvent.press(await screen.findByTestId('question-next'));
    expect(screen.getByText('Write a few words, or choose “Not sure yet”.')).toBeOnTheScreen();
    expect(mocked.saveAnswer).not.toHaveBeenCalled();
    await fireEvent.press(screen.getByTestId('question-not-sure'));
    await waitFor(() =>
      expect(mocked.saveAnswer).toHaveBeenCalledWith('about_you', { state: 'not_sure', revision: 0 }),
    );
    expect(
      await screen.findByRole('header', { name: 'In a conversation, you’re more of a…' }),
    ).toBeOnTheScreen();
    expect(screen.getByTestId('questions-previous')).toHaveTextContent(/Not sure yet/);
    // A choice question needs one choice.
    await fireEvent.press(screen.getByTestId('question-next'));
    expect(screen.getByText('Choose one, or “Not sure yet”.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('radio', { name: 'Listener' }));
    await fireEvent.press(screen.getByTestId('question-next'));
    await waitFor(() =>
      expect(mocked.saveAnswer).toHaveBeenLastCalledWith('talk_style', {
        state: 'answered',
        choices: ['listener'],
        revision: 0,
      }),
    );
  });

  test('coming back opens the first unanswered question with “Welcome back” and the saved draft', async () => {
    serve([...ALL.slice(0, 2), answer('enjoy_talking', { state: 'draft', text: 'Old fi', revision: 3 })]);
    await show(<QuestionsScreen mode="standalone" />);
    expect(await screen.findByText('Welcome back')).toBeOnTheScreen();
    expect(screen.getByRole('header', { name: 'Which recipe would you teach a friend?' })).toBeOnTheScreen();
    expect(screen.getByTestId('question-text')).toHaveDisplayValue('Old fi');
    await fireEvent.changeText(screen.getByTestId('question-text'), 'Old films');
    await fireEvent.press(screen.getByTestId('question-next'));
    await waitFor(() =>
      expect(mocked.saveAnswer).toHaveBeenCalledWith('enjoy_talking', {
        state: 'answered',
        text: 'Old films',
        revision: 3,
      }),
    );
  });

  test('typing saves a draft after a pause and says “Saved” quietly', async () => {
    jest.useFakeTimers();
    await show(<QuestionsScreen mode="onboarding" />);
    await act(async () => {
      await jest.advanceTimersByTimeAsync(50);
    });
    await fireEvent.changeText(screen.getByTestId('question-text'), 'Quiet');
    await fireEvent.changeText(screen.getByTestId('question-text'), 'Quiet at first');
    await act(async () => {
      await jest.advanceTimersByTimeAsync(1000);
    });
    expect(mocked.saveAnswer).toHaveBeenCalledTimes(1); // one draft for the pause, not one per keystroke
    expect(mocked.saveAnswer).toHaveBeenCalledWith('about_you', {
      state: 'draft',
      text: 'Quiet at first',
      revision: 0,
    });
    expect(screen.getByTestId('question-status')).toHaveTextContent('Saved');
    // The final answer replaces the draft's revision.
    await fireEvent.press(screen.getByTestId('question-next'));
    await act(async () => {
      await jest.advanceTimersByTimeAsync(10);
    });
    expect(mocked.saveAnswer).toHaveBeenLastCalledWith('about_you', {
      state: 'answered',
      text: 'Quiet at first',
      revision: 1,
    });
  });

  test('offline: the words are kept on this phone and come back after a restart', async () => {
    mocked.saveAnswer.mockRejectedValue(new ApiError(0, 'network_error', 'offline'));
    const first = await show(<QuestionsScreen mode="onboarding" />);
    await fireEvent.changeText(await screen.findByTestId('question-text'), 'Written on the train');
    await fireEvent.press(screen.getByTestId('question-next'));
    expect(await screen.findByText('Kept on this phone')).toBeOnTheScreen();
    expect(
      screen.getByRole('header', { name: 'When you meet someone, how do you break the ice?' }),
    ).toBeOnTheScreen(); // didn't move on
    await first.unmount();
    await show(<QuestionsScreen mode="onboarding" />);
    expect(await screen.findByTestId('question-text')).toHaveDisplayValue('Written on the train');
    expect(screen.getByText('Kept on this phone')).toBeOnTheScreen();
  });

  test('an error keeps every word', async () => {
    mocked.saveAnswer.mockRejectedValue(new ApiError(500, 'internal_error', 'boom'));
    await show(<QuestionsScreen mode="onboarding" />);
    await fireEvent.changeText(await screen.findByTestId('question-text'), 'Every word');
    await fireEvent.press(screen.getByTestId('question-next'));
    expect(await screen.findByText('Not saved yet. Your words are still here.')).toBeOnTheScreen();
    expect(screen.getByTestId('question-text')).toHaveDisplayValue('Every word');
  });

  test('a change on another device is shown, never overwritten, and the next save uses its revision', async () => {
    mocked.saveAnswer.mockImplementationOnce(async () => {
      // Meanwhile, the tablet saved this answer.
      serve([answer('about_you', { text: 'From my tablet', revision: 4 })]);
      throw new ApiError(409, 'answer_changed', 'changed');
    });
    await show(<QuestionsScreen mode="onboarding" />);
    await fireEvent.changeText(await screen.findByTestId('question-text'), 'From my phone');
    await fireEvent.press(screen.getByTestId('question-next'));
    expect(
      await screen.findByText('You changed this on another device. Here is the newer answer.'),
    ).toBeOnTheScreen();
    expect(screen.getByTestId('question-text')).toHaveDisplayValue('From my tablet');
    await fireEvent.press(screen.getByTestId('question-next'));
    await waitFor(() =>
      expect(mocked.saveAnswer).toHaveBeenLastCalledWith('about_you', {
        state: 'answered',
        text: 'From my tablet',
        revision: 4,
      }),
    );
  });

  test('motivation takes up to three; the last question activates the account', async () => {
    mocked.completeOnboarding.mockResolvedValue(account({ status: 'active' }));
    serve(ALL.slice(0, 4));
    await show(<QuestionsScreen mode="onboarding" />);
    expect(await screen.findByRole('header', { name: 'Why Arabic?' })).toBeOnTheScreen();
    for (const name of ['Travel', 'Family', 'Work', 'Study'])
      await fireEvent.press(screen.getByRole('checkbox', { name }));
    expect(screen.getByRole('checkbox', { name: 'Study' })).not.toBeChecked();
    expect(screen.queryByTestId('question-not-sure')).toBeNull();
    await fireEvent.press(screen.getByTestId('question-next'));
    expect(mocked.saveAnswer).not.toHaveBeenCalled();
    await fireEvent.changeText(screen.getByTestId('why-words'), 'Songs');
    await fireEvent.press(screen.getByTestId('question-next'));
    await waitFor(() =>
      expect(mocked.saveAnswer).toHaveBeenCalledWith('motivation', {
        state: 'answered',
        choices: ['travel', 'family', 'work'],
        text: 'Songs',
        revision: 0,
      }),
    );
    expect(
      await screen.findByRole('header', { name: 'How often would you like to practise?' }),
    ).toBeOnTheScreen();
    expect(screen.getByTestId('question-next')).toHaveTextContent('Done');
    await fireEvent.press(screen.getByRole('radio', { name: 'A few times a week' }));
    await fireEvent.press(screen.getByTestId('question-next'));
    await waitFor(() => expect(mockRouter.replace).toHaveBeenCalledWith('/home'));
    expect(mocked.completeOnboarding).toHaveBeenCalledTimes(1);
  });

  test('editing one answer from How we match you saves it and goes back', async () => {
    serve(ALL, true);
    await show(<QuestionsScreen mode="standalone" only="talk_style" />);
    expect(await screen.findByRole('radio', { name: 'Listener' })).toBeChecked();
    expect(screen.queryByText('Welcome back')).toBeNull();
    await fireEvent.press(screen.getByRole('radio', { name: 'Talker' }));
    await fireEvent.press(screen.getByTestId('question-next'));
    await waitFor(() =>
      expect(mocked.saveAnswer).toHaveBeenCalledWith('talk_style', {
        state: 'answered',
        choices: ['talker'],
        revision: 1,
      }),
    );
    await waitFor(() => expect(mockRouter.back).toHaveBeenCalled());
  });

  test('a failed load offers a retry', async () => {
    mocked.questions.mockRejectedValueOnce(new ApiError(0, 'network_error', 'x'));
    await show(<QuestionsScreen mode="onboarding" />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Try again' }));
    expect(await screen.findByTestId('question-text')).toBeOnTheScreen();
  });

  test('in Arabic', async () => {
    await switchToArabic();
    await show(<QuestionsScreen mode="onboarding" />);
    expect(
      await screen.findByRole('header', { name: 'كيف تبدأ الحديث مع شخص تلتقيه لأول مرة؟' }),
    ).toBeOnTheScreen();
    expect(screen.getByRole('button', { name: 'لست متأكدًا بعد' })).toBeOnTheScreen();
    expect(screen.getByRole('progressbar', { name: 'السؤال 1 من 6' })).toBeOnTheScreen();
  });

  test('signing out forgets what was kept on this phone', async () => {
    mocked.saveAnswer.mockRejectedValue(new ApiError(0, 'network_error', 'offline'));
    await show(<QuestionsScreen mode="onboarding" />);
    await fireEvent.changeText(await screen.findByTestId('question-text'), 'Private words');
    await fireEvent.press(screen.getByTestId('question-next'));
    await screen.findByText('Kept on this phone');
    expect(Storage.getAllKeysSync().some((key) => key.startsWith('question-draft:'))).toBe(true);
    mocked.signOut.mockResolvedValue(undefined);
    await act(async () => endSession(api.signOut));
    expect(Storage.getAllKeysSync().some((key) => key.startsWith('question-draft:'))).toBe(false);
  });
});

describe('How we match you', () => {
  test('a readable summary only the person sees; tap a line to change it', async () => {
    serve(ALL, true);
    await show(<HowWeMatchScreen />);
    expect(await screen.findByTestId('how-partner-limit')).toHaveTextContent(
      'You can have up to 3 active partners, one new introduction at a time.',
    );
    expect(await screen.findByText('Only you see this.')).toBeOnTheScreen();
    expect(screen.getByTestId('how-line-about_you')).toHaveTextContent(
      /You describe yourself as.*Quiet at first/,
    );
    expect(screen.getByTestId('how-line-talk_style')).toHaveTextContent(/Listener/);
    expect(screen.getByTestId('how-line-partner_qualities')).toHaveTextContent(/Not sure yet/);
    expect(screen.getByTestId('how-line-motivation')).toHaveTextContent(/Family, Travel/);
    expect(screen.getByText('You’re ready for introductions.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'Change: You enjoy talking about' }));
    expect(mockRouter.push).toHaveBeenCalledWith({
      pathname: '/questions',
      params: { only: 'enjoy_talking' },
    });
  });

  test('removing a line is checked by revision and can be undone', async () => {
    serve(ALL, true);
    mocked.removeAnswer.mockResolvedValue(undefined);
    await show(<HowWeMatchScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Remove: You enjoy talking about' }));
    await waitFor(() => expect(mocked.removeAnswer).toHaveBeenCalledWith('enjoy_talking', 1));
    expect(await screen.findByText(/Removed. You won’t be suggested/)).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'Undo' }));
    await waitFor(() =>
      expect(mocked.saveAnswer).toHaveBeenCalledWith('enjoy_talking', {
        state: 'answered',
        text: 'Old films',
        revision: 0,
      }),
    );
  });

  test('missing answers say so and lead to the rest of the questions', async () => {
    serve(ALL.slice(0, 2));
    await show(<HowWeMatchScreen />);
    expect(await screen.findByTestId('how-line-enjoy_talking')).toHaveTextContent(/Not answered yet/);
    expect(screen.queryByRole('button', { name: 'Remove: You enjoy talking about' })).toBeNull();
    expect(screen.getByText(/Answer every question, or choose “Not sure yet”/)).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'Answer the rest' }));
    expect(mockRouter.push).toHaveBeenCalledWith('/questions');
  });
});

test('a saved AI question is shown exactly and the swap cap is enforced', async () => {
  const data = questions();
  data.questions = data.questions.map((q) =>
    q.code === 'about_you' ? { ...q, prompt: 'How do you start a chat?', source: 'ai', swaps: 2 } : q,
  );
  mocked.questions.mockResolvedValue(data);
  await show(<QuestionsScreen mode="standalone" />);
  expect(await screen.findByText('How do you start a chat?')).toBeOnTheScreen();
  expect(screen.getByTestId('ai-question-badge')).toHaveStyle({ alignSelf: 'flex-start' });
  expect(screen.getByText('AI question')).toBeOnTheScreen();
  expect(screen.queryByTestId('question-swap')).toBeNull();
});

test('a minimal reply gets one optional example request with the original text intact', async () => {
  await show(<QuestionsScreen mode="onboarding" />);
  await fireEvent.changeText(await screen.findByTestId('question-text'), 'yes');
  await fireEvent.press(screen.getByTestId('question-next'));
  expect(await screen.findByText(/Could you give an example/)).toBeOnTheScreen();
  expect(screen.getByDisplayValue('yes')).toBeOnTheScreen();
  await fireEvent.press(screen.getByTestId('question-next'));
  expect(await screen.findByRole('radio', { name: 'Listener' })).toBeOnTheScreen();
  expect(server[0]).toMatchObject({ state: 'answered', text: 'yes' });
  await fireEvent.press(screen.getByRole('radio', { name: 'Listener' }));
  await fireEvent.press(screen.getByTestId('question-next'));
  await fireEvent.changeText(await screen.findByTestId('question-text'), 'نعم');
  await fireEvent.press(screen.getByTestId('question-next'));
  await waitFor(() =>
    expect(server.find((a) => a.question === 'enjoy_talking')).toMatchObject({
      state: 'answered',
      text: 'نعم',
    }),
  );
  expect(screen.queryByText(/Could you give an example/)).toBeNull();
});

test('preparing a draft needs a notice, complete questions and some written detail', async () => {
  const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });
  mocked.profilePage.mockResolvedValue({
    state: 'empty',
    revision: 0,
    tiers: {},
    translations: {},
    published: {},
    draft: {},
  });
  for (const data of [
    { ...questions(ALL), notice_accepted: false },
    { ...questions(ALL.slice(1)), notice_accepted: true },
    {
      ...questions(ALL.map((a) => ({ ...a, text: null, state: 'not_sure' as const }))),
      notice_accepted: true,
    },
  ]) {
    client.setQueryData(QUESTIONS_KEY, data);
    prepareOwnerPage(client, 'en');
    expect(mocked.profilePage).not.toHaveBeenCalled();
  }
  client.setQueryData(QUESTIONS_KEY, { ...questions(ALL), notice_accepted: true });
  prepareOwnerPage(client, 'en');
  await waitFor(() => expect(mocked.profilePage).toHaveBeenCalledWith({ action: 'prepare' }));
  client.clear();
});

test.each(['en', 'ar'])(
  'unfinished starters stay private drafts and preserve typing in %s',
  async (locale) => {
    const ar = locale === 'ar';
    if (ar) await switchToArabic();
    const data = questions();
    const starters = ar ? ['أتذكر…', 'أفكر في…', 'أحب…'] : ['I remember…', 'I think of…', 'I like…'];
    data.questions = data.questions.map((q) =>
      q.code === 'about_you'
        ? { ...q, prompt: ar ? 'ماذا تتذكر؟' : 'What do you remember?', source: 'ai', starters }
        : q,
    );
    mocked.questions.mockResolvedValue(data);
    await show(<QuestionsScreen mode="standalone" />);
    await fireEvent.press(await screen.findByText(starters[0]!));
    const field = screen.getByTestId('question-text');
    expect(field).toHaveDisplayValue(ar ? 'أتذكر ' : 'I remember ');
    await fireEvent.press(screen.getByTestId('question-next'));
    expect(
      await screen.findByText(
        ar ? 'أكمل الجملة، أو اختر «لست متأكدًا بعد».' : 'Finish the sentence, or choose Not sure yet.',
      ),
    ).toBeOnTheScreen();
    await fireEvent.changeText(field, 'My words');
    await fireEvent.press(screen.getByText(starters[1]!));
    expect(field).toHaveDisplayValue('My words');
  },
);

test.each(['en', 'ar'])('Why never offers a skip in instructions or validation in %s', async (lang) => {
  const ar = lang === 'ar';
  if (ar) await switchToArabic();
  serve(ALL.slice(0, 4));
  await show(<QuestionsScreen mode="onboarding" />);
  await screen.findByTestId('why-words');
  expect(screen.getByText(ar ? 'اختر من سبب واحد إلى 3 أسباب.' : 'Choose 1 to 3 reasons.')).toBeOnTheScreen();
  await fireEvent.press(screen.getByTestId('question-next'));
  expect(screen.getByText(ar ? 'اكتب كلمة واحدة على الأقل.' : 'Write at least one word.')).toBeOnTheScreen();
});
