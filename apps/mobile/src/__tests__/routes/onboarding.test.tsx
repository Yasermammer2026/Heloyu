import '@/test-support/router';

import { ApiError, type Onboarding, type Questions } from '@heloyu/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react-native';
import type { ReactNode } from 'react';

import OnboardingResume from '@/app/(app)/onboarding';
import '@/providers/i18n';
import { api } from '@/lib/api';

jest.mock('@/lib/api', () => ({ api: { onboarding: jest.fn(), questions: jest.fn() } }));
const onboarding = jest.mocked(api.onboarding);
const questions = jest.mocked(api.questions);

const CODES = [
  'about_you',
  'talk_style',
  'enjoy_talking',
  'partner_qualities',
  'motivation',
  'frequency',
] as const;
const questionsState = (answered: number): Questions => ({
  version: 1,
  questions: CODES.map((code) => ({ code, kind: 'text', choices: [], max_choices: 1, max_chars: 280 })),
  answers: CODES.slice(0, answered).map((question) => ({
    question,
    state: 'not_sure',
    text: null,
    choices: [],
    revision: 1,
  })),
  ready_for_matching: false,
});

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

const state = (step: Onboarding['step']) =>
  ({
    step,
    languages: { targets: [], spoken: [] },
    profile: {},
    preferences: null,
    spark: false,
  }) as unknown as Onboarding;

beforeEach(() => {
  onboarding.mockReset();
  questions.mockReset().mockResolvedValue(questionsState(6));
});

test.each([
  ['languages', '/onboarding/languages'],
  ['you', '/onboarding/you'],
  ['rhythm', '/onboarding/rhythm'],
  ['promise', '/onboarding/promise'],
] as const)('a saved %s step resumes at %s', async (step, href) => {
  onboarding.mockResolvedValue(state(step));
  await render(<OnboardingResume />, { wrapper });
  expect(await screen.findByText(`redirect:${href}`)).toBeOnTheScreen();
  expect(questions).not.toHaveBeenCalled();
});

test('after agreement, resume unanswered questions without another promise', async () => {
  onboarding.mockResolvedValue(state('questions'));
  questions.mockResolvedValue(questionsState(5));
  await render(<OnboardingResume />, { wrapper });
  expect(await screen.findByText('redirect:/onboarding/questions')).toBeOnTheScreen();
});

test('earlier steps never wait for the questions', async () => {
  onboarding.mockResolvedValue(state('you'));
  await render(<OnboardingResume />, { wrapper });
  expect(await screen.findByText('redirect:/onboarding/you')).toBeOnTheScreen();
  expect(questions).not.toHaveBeenCalled();
});

test('a failed questions load offers a retry', async () => {
  onboarding.mockResolvedValue(state('questions'));
  questions.mockRejectedValueOnce(new ApiError(0, 'network_error', 'x'));
  await render(<OnboardingResume />, { wrapper });
  await fireEvent.press(await screen.findByRole('button', { name: 'Try again' }));
  expect(await screen.findByText('redirect:/onboarding/questions')).toBeOnTheScreen();
});

test('a failed load offers a retry that resumes', async () => {
  onboarding.mockRejectedValueOnce(new ApiError(0, 'network_error', 'x')).mockResolvedValue(state('rhythm'));
  await render(<OnboardingResume />, { wrapper });
  await fireEvent.press(await screen.findByRole('button', { name: 'Try again' }));
  expect(await screen.findByText('redirect:/onboarding/rhythm')).toBeOnTheScreen();
});
