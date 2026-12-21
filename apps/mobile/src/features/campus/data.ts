import { ApiError, type Campus } from '@heloyu/api-client';
import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

import { secure } from '@/features/auth/secure';
import { api } from '@/lib/api';

export const CAMPUS_KEY = ['campus'] as const;

/** The person's membership and the invite that brought them. */
export function useCampus(enabled = true) {
  return useQuery({ queryKey: CAMPUS_KEY, queryFn: () => api.campus(), enabled });
}

export function campusActive(campus: Campus | undefined): boolean {
  return campus?.membership?.status === 'active';
}

// --- Things remembered from before sign-in: an invite link and "Student? Use your uni email". ---
const INVITE = 'heloyu.campus.invite';
const INTENT = 'heloyu.campus.intent';

export const pendingCampus = {
  invite: () => secure.get(INVITE),
  setInvite: (slug: string) => secure.set(INVITE, slug),
  clearInvite: () => secure.remove(INVITE),
  wantsCampus: async () => (await secure.get(INTENT)) === '1',
  setWantsCampus: () => secure.set(INTENT, '1'),
  clearWantsCampus: () => secure.remove(INTENT),
};

/** Records a remembered invite once the person is signed in and past the age check. Links that no longer
 * work are forgotten; a network failure keeps the invite for the next launch. */
export async function attributePendingInvite(): Promise<void> {
  const slug = await pendingCampus.invite();
  if (!slug) return;
  try {
    await api.attributeInvite(slug);
    await pendingCampus.setWantsCampus(); // an invite means the person will be offered Campus after onboarding
    await pendingCampus.clearInvite();
  } catch (error) {
    if (error instanceof ApiError && [404, 410, 422].includes(error.status))
      await pendingCampus.clearInvite();
  }
}

/** Where to go after the promise: the Campus step if the person came as a student or by invite. */
export async function afterOnboardingHref(): Promise<'/campus' | '/home'> {
  return (await pendingCampus.wantsCampus()) ? '/campus' : '/home';
}

function plausibleAddress(email: string): string | null {
  const trimmed = email.trim();
  const at = trimmed.lastIndexOf('@');
  if (at < 1) return null;
  const domain = trimmed.slice(at + 1);
  return /^[^.\s]+(\.[^.\s]+)+$/.test(domain) ? trimmed : null;
}

/** The university that issues this address, looked up as the person types (V3 p. 8). */
export function useUniversityMatch(email: string) {
  const [debounced, setDebounced] = useState(email);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(email), 350);
    return () => clearTimeout(timer);
  }, [email]);
  const address = plausibleAddress(debounced);
  return useQuery({
    queryKey: ['university-match', address?.toLowerCase()],
    queryFn: () => api.matchUniversity(address ?? ''),
    enabled: address !== null,
    retry: false,
    staleTime: 10 * 60_000,
  });
}

export function useInvite(slug: string | null) {
  return useQuery({
    queryKey: ['invite', slug],
    queryFn: () => api.invite(slug ?? ''),
    enabled: !!slug,
    retry: false,
  });
}
