import type { AiProfile, SuggestionCategory } from '@heloyu/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from '@/lib/api';

export const AI_PROFILE_KEY = ['ai-profile'] as const;
/** While suggestions are being made, look again now and then; nothing is pushed to the phone. */
export const WORKING_POLL_MS = 5_000;

export function useAiProfile(enabled = true) {
  return useQuery({
    queryKey: AI_PROFILE_KEY,
    queryFn: () => api.aiProfile(),
    enabled,
    refetchInterval: (query) => (query.state.data?.state === 'working' ? WORKING_POLL_MS : false),
  });
}

export function useSetAiConsent() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (enabled: boolean | 'erase') =>
      enabled === 'erase' ? api.setAiProfileConsent(false, true) : api.setAiProfileConsent(enabled),
    onSuccess: (profile) => {
      client.setQueryData<AiProfile>(AI_PROFILE_KEY, profile);
      client.removeQueries({ queryKey: ['owner-page'] });
      void client.invalidateQueries({ queryKey: ['consents'] });
      void client.invalidateQueries({ queryKey: ['questions'] });
      void client.invalidateQueries({ queryKey: ['matching'] });
    },
  });
}

type Item = { category: SuggestionCategory; value: string };

function moved(profile: AiProfile, { category, value }: Item, removing: boolean): AiProfile {
  const from = removing ? profile.suggestions : profile.removed;
  const to = removing ? profile.removed : profile.suggestions;
  const next = {
    from: { ...from, [category]: from[category].filter((item) => item !== value) },
    to: { ...to, [category]: [...to[category].filter((item) => item !== value), value] },
  };
  return removing
    ? { ...profile, suggestions: next.from, removed: next.to }
    : { ...profile, suggestions: next.to, removed: next.from };
}

/** Removes (or restores) one suggestion at once on screen; the server keeps it removed for good. */
function useMoveSuggestion(removing: boolean) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (item: Item) =>
      removing
        ? api.removeSuggestion(item.category, item.value)
        : api.restoreSuggestion(item.category, item.value),
    onMutate: async (item) => {
      await client.cancelQueries({ queryKey: AI_PROFILE_KEY });
      const before = client.getQueryData<AiProfile>(AI_PROFILE_KEY);
      if (before) client.setQueryData(AI_PROFILE_KEY, moved(before, item, removing));
      return { before };
    },
    onError: (_error, _item, context) => {
      if (context?.before) client.setQueryData(AI_PROFILE_KEY, context.before);
    },
    onSettled: () => void client.invalidateQueries({ queryKey: AI_PROFILE_KEY }),
  });
}

export const useRemoveSuggestion = () => useMoveSuggestion(true);
export const useRestoreSuggestion = () => useMoveSuggestion(false);
