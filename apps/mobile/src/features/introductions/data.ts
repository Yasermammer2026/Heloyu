import type {
  Introduction,
  MatchFormat,
  Matching,
  MatchingAction,
  Onboarding,
  Room,
  RoomListItem,
} from '@heloyu/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from '@/lib/api';
import { ONBOARDING_KEY } from '@/features/onboarding';
import { toDataUri } from '@/lib/photo';

export const MATCHING_KEY = ['matching'] as const;
export const ROOMS_KEY = ['rooms'] as const;
export const HELLO_KEY = ['hello'] as const;
export const introductionKey = (id: string) => ['introduction', id] as const;
export const roomKey = (id: string, locale: string) => ['room', id, locale] as const;

/** While someone is waiting or an introduction is open, look again now and then: nothing is pushed to
 * the phone yet (Phase 5), and the e-mail covers the app being closed. */
export const LOOKING_POLL_MS = 15_000;

function looking(matching: Matching | undefined): boolean {
  return (
    matching?.formats.some(
      (format) => format.state === 'waiting' || format.introduction?.my_response === 'accepted',
    ) ?? false
  );
}

export function useMatching(enabled = true) {
  return useQuery({
    queryKey: MATCHING_KEY,
    queryFn: () => api.matching(),
    enabled,
    refetchInterval: (query) => (looking(query.state.data) ? LOOKING_POLL_MS : false),
  });
}

export function useChangeMatching() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ format, action }: { format: MatchFormat; action: MatchingAction | 'allow' }) =>
      action === 'allow' ? api.allowBackup() : api.changeMatching(format, action),
    onSuccess: (matching) => client.setQueryData<Matching>(MATCHING_KEY, matching),
  });
}

/**
 * Start looking in a format the person hasn't chosen yet: first add it to their preferences (everything
 * else saved exactly as it was, frequency left alone), then start. The server refuses an unchosen format.
 */
export function useChooseFormat() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ format, onboarding }: { format: MatchFormat; onboarding: Onboarding }) => {
      const prefs = onboarding.preferences;
      if (!prefs || !onboarding.profile.gender) throw new Error('no preferences yet');
      const next = await api.putPreferences({
        interests: prefs.interests,
        modes: prefs.modes,
        formats: [...new Set([...prefs.formats, format])],
        usually_free: prefs.usually_free,
        comfortable_with: prefs.comfortable_with,
        gender: onboarding.profile.gender,
        scope: prefs.scope,
        timezone: prefs.timezone,
      });
      client.setQueryData(ONBOARDING_KEY, next);
      return api.changeMatching(format, 'start');
    },
    onSuccess: (matching) => client.setQueryData<Matching>(MATCHING_KEY, matching),
  });
}

export function useIntroduction(id: string) {
  const client = useQueryClient();
  return useQuery({
    queryKey: introductionKey(id),
    queryFn: async () => {
      const result = await api.introduction(id);
      if (result.state === 'accepted' && result.room_id) {
        await Promise.all([
          client.invalidateQueries({ queryKey: ROOMS_KEY }),
          client.invalidateQueries({ queryKey: MATCHING_KEY }),
        ]);
      }
      return result;
    },
    // Waiting for the other person: look again, so "It's a yes" arrives without a pull.
    refetchInterval: (query) =>
      query.state.data?.state === 'offered' && query.state.data.my_response === 'accepted'
        ? LOOKING_POLL_MS
        : false,
  });
}

export type Answer = 'keep' | 'accept' | 'decline' | 'withdraw';

export function useAnswer(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (answer: Answer) =>
      answer === 'keep'
        ? api.keepWaiting(id)
        : answer === 'accept'
          ? api.acceptIntroduction(id)
          : answer === 'decline'
            ? api.declineIntroduction(id)
            : api.withdrawIntroduction(id),
    onSuccess: (introduction) => {
      client.setQueryData<Introduction>(introductionKey(id), introduction);
      void client.invalidateQueries({ queryKey: MATCHING_KEY });
      if (introduction.room_id) void client.invalidateQueries({ queryKey: ROOMS_KEY });
    },
  });
}

/** Another person's photo, only when the server says it may be shown; never cached on disk. */
export function useIntroductionPhoto(id: string, userId: string, shown: boolean) {
  return useQuery({
    queryKey: ['introduction-photo', id, userId],
    queryFn: async () => toDataUri(await api.introductionPhoto(id, userId)),
    enabled: shown,
    staleTime: 5 * 60_000,
    gcTime: 5 * 60_000,
    retry: false,
  });
}

export function useRooms(enabled = true) {
  return useQuery({ queryKey: ROOMS_KEY, queryFn: () => api.rooms(), enabled });
}

export function useRoom(id: string, locale: 'en' | 'ar') {
  return useQuery({
    queryKey: roomKey(id, locale),
    queryFn: () => api.room(id, locale),
    refetchInterval: (q) =>
      q.state.data?.on_break || q.state.data?.partner_on_break ? LOOKING_POLL_MS : false,
    retry: false,
  });
}

export function useRoomPhoto(roomId: string, userId: string, shown: boolean) {
  return useQuery({
    queryKey: ['room-photo', roomId, userId],
    queryFn: async () => toDataUri(await api.roomPhoto(roomId, userId)),
    enabled: shown,
    staleTime: 5 * 60_000,
    gcTime: 5 * 60_000,
    retry: false,
  });
}

function useRoomChange<T>(id: string, run: (value: T) => Promise<unknown>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: run,
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['room', id] });
      void client.invalidateQueries({ queryKey: ROOMS_KEY });
      void client.invalidateQueries({ queryKey: MATCHING_KEY });
    },
  });
}

export function useMuteRoom(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (muted: boolean) => api.muteRoom(id, muted),
    onMutate: async (muted) => {
      for (const locale of ['en', 'ar'] as const) {
        const key = roomKey(id, locale);
        const before = client.getQueryData<Room>(key);
        if (before) client.setQueryData<Room>(key, { ...before, muted });
      }
      const list = client.getQueryData<RoomListItem[]>(ROOMS_KEY);
      if (list)
        client.setQueryData(
          ROOMS_KEY,
          list.map((room) => (room.id === id ? { ...room, muted } : room)),
        );
    },
    onSettled: () => {
      void client.invalidateQueries({ queryKey: ['room', id] });
      void client.invalidateQueries({ queryKey: ROOMS_KEY });
    },
  });
}

/** Start or end your own break from this partnership (CIR-10). The matching state changes with it. */
export function useSetBreak(id: string) {
  return useRoomChange<boolean | 'withdraw'>(id, (onBreak) => api.setBreak(id, onBreak));
}

export function useLeaveRoom(id: string) {
  return useRoomChange<void>(id, () => api.leaveRoom(id));
}

export function useSetClose(id: string) {
  return useRoomChange<{ userId: string; close: boolean }>(id, ({ userId, close }) =>
    api.setClose(id, userId, close),
  );
}

export function useHello() {
  return useQuery({ queryKey: HELLO_KEY, queryFn: () => api.hello() });
}

export function useSaveHello() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (text: string | null) => api.saveHello(text),
    onSuccess: (hello) => client.setQueryData(HELLO_KEY, hello),
  });
}
