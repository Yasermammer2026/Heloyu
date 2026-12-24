import type { Answer, AnswerBody, QuestionCode, Questions } from '@heloyu/api-client';
import { type QueryClient, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from '@/lib/api';

export const QUESTIONS_KEY = ['questions'] as const;

/** The questions about you, your answers and readiness for matching. Only you see them. */
export function useQuestions(enabled = true) {
  return useQuery({ queryKey: QUESTIONS_KEY, queryFn: () => api.questions(), enabled });
}

/** True once every question is answered or "Not sure yet" (drafts don't count). */
export function questionsDone(data: Questions | undefined): boolean {
  if (!data) return false;
  const done = new Set(
    data.answers.filter((answer) => answer.state !== 'draft').map((answer) => answer.question),
  );
  return data.questions.every((question) => done.has(question.code));
}

function withAnswer(data: Questions, answer: Answer): Questions {
  const answers = [...data.answers.filter((item) => item.question !== answer.question), answer];
  const next = { ...data, answers };
  return { ...next, ready_for_matching: data.ready_for_matching || questionsDone(next) };
}

/** Saves one answer and puts it in the cached copy. Readiness is confirmed by the next refetch. */
export function useSaveAnswer() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ code, body }: { code: QuestionCode; body: AnswerBody }) => api.saveAnswer(code, body),
    onSuccess: (answer) => {
      client.setQueryData<Questions>(QUESTIONS_KEY, (data) => (data ? withAnswer(data, answer) : data));
      if (answer.state !== 'draft') void client.invalidateQueries({ queryKey: ['owner-page'] });
      if (answer.state !== 'draft') void client.invalidateQueries({ queryKey: QUESTIONS_KEY });
      if (answer.question === 'frequency') void client.invalidateQueries({ queryKey: ['settings'] });
    },
  });
}

export function useRemoveAnswer() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ code, revision }: { code: QuestionCode; revision: number }) =>
      api.removeAnswer(code, revision),
    onSettled: (_result, _error, { code }) => {
      void client.invalidateQueries({ queryKey: QUESTIONS_KEY });
      if (code === 'frequency') void client.invalidateQueries({ queryKey: ['settings'] });
    },
  });
}

export function answerOf(data: Questions | undefined, code: QuestionCode): Answer | undefined {
  return data?.answers.find((answer) => answer.question === code);
}

/** Kick off the private page after completion without waiting for generation to navigate. */
export function prepareOwnerPage(client: QueryClient, language: string) {
  const data = client.getQueryData<Questions>(QUESTIONS_KEY);
  if (
    !data?.notice_accepted ||
    !questionsDone(data) ||
    !data.answers.some((a) => a.state === 'answered' && a.text)
  )
    return;
  void client.prefetchQuery({
    queryKey: ['owner-page', language],
    queryFn: () => api.profilePage({ action: 'prepare' }),
    retry: false,
    staleTime: 0,
  });
}
