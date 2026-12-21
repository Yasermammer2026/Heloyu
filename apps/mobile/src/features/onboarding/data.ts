import type { AppLanguage, Level, Onboarding, OnboardingStep } from '@heloyu/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { getCalendars } from 'expo-localization';

import { api } from '@/lib/api';

export const STEPS: readonly OnboardingStep[] = ['languages', 'you', 'rhythm', 'promise'];
export const ONBOARDING_KEY = ['onboarding'] as const;

/** The six level bubbles of V3 p. 4, smallest to largest. "Not sure yet" is offered beside them. */
export const LEVEL_STEPS: readonly Level[] = ['a1', 'a2', 'b1', 'b2', 'c1', 'c2'];

/** Languages offered as cards before any search (V3 p. 4), for each interface language. */
export const FEATURED: Record<AppLanguage, readonly string[]> = {
  en: ['ar', 'arz', 'es', 'fr', 'de', 'ru'],
  ar: ['en', 'fr', 'es', 'de', 'tr', 'ru'],
};

export function stepNumber(step: OnboardingStep): number {
  return STEPS.indexOf(step) + 1;
}

export function stepHref(step: OnboardingStep) {
  return `/onboarding/${step}` as const;
}

/** Everything saved so far, and the first unanswered step (the server decides). */
export function useOnboarding() {
  return useQuery({ queryKey: ONBOARDING_KEY, queryFn: () => api.onboarding() });
}

/** Saves one step; the server answers with the whole onboarding state, which replaces the cached copy. */
export function useSaveStep<Body>(save: (body: Body) => Promise<Onboarding>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Body) => save(body),
    onSuccess: (state) => client.setQueryData(ONBOARDING_KEY, state),
  });
}

/** The whole catalogue, named in the interface language (it is small; search goes to the server). */
export function useCatalogue(locale: AppLanguage) {
  return useQuery({
    queryKey: ['languages', locale],
    queryFn: () => api.searchLanguages({ locale, limit: 100 }),
    staleTime: 10 * 60_000,
  });
}

/** The device's IANA time zone, for matching availability. A setting, never a location. */
export function deviceTimeZone(): string {
  return getCalendars()[0]?.timeZone ?? 'UTC';
}
