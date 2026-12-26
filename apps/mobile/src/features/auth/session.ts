import { ApiError, createApiClient, type Account, type Session, type TokenSource } from '@heloyu/api-client';
import { create } from 'zustand';

import { env } from '@/lib/env';

import { keys, secure } from './secure';

export type SessionPhase = 'loading' | 'signedOut' | 'signedIn' | 'offline';

interface SessionState {
  phase: SessionPhase;
  account: Account | null;
}

/** Who is signed in. The access token lives only in memory; the refresh token only in the keystore. */
export const useSession = create<SessionState>(() => ({ phase: 'loading', account: null }));

let accessToken: string | null = null;
let refreshing: Promise<string | null> | null = null;

// Refresh calls bypass the token source (they carry the refresh token in the body).
const plain = createApiClient({ baseUrl: env.apiUrl });

async function store(session: Session): Promise<void> {
  accessToken = session.access_token;
  await secure.set(keys.refreshToken, session.refresh_token);
}

const endHandlers = new Set<(accountId: string) => void>();

/** Runs when a session ends here (sign-out, or the server ending it), e.g. to forget local drafts. */
export function onSessionEnd(handler: (accountId: string) => void): () => void {
  endHandlers.add(handler);
  return () => endHandlers.delete(handler);
}

async function clear(): Promise<void> {
  const accountId = useSession.getState().account?.id;
  accessToken = null;
  await secure.remove(keys.refreshToken);
  useSession.setState({ phase: 'signedOut', account: null });
  if (accountId) for (const handler of endHandlers) handler(accountId);
}

async function refreshOnce(): Promise<string | null> {
  const refreshToken = await secure.get(keys.refreshToken);
  if (!refreshToken) {
    await clear();
    return null;
  }
  try {
    const session = await plain.refresh(refreshToken);
    await store(session);
    useSession.setState({ phase: 'signedIn', account: session.account });
    return session.access_token;
  } catch (error) {
    // Only the API saying "no" ends the session; being offline keeps the refresh token for later.
    if (error instanceof ApiError && error.status >= 400 && error.status < 500) await clear();
    throw error;
  }
}

/** Single-flight refresh: concurrent 401s share one refresh, so a rotated token is never reused. */
export function refreshSession(): Promise<string | null> {
  refreshing ??= refreshOnce().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

export const tokenSource: TokenSource = {
  accessToken: async () => accessToken,
  refresh: async () => {
    try {
      return await refreshSession();
    } catch {
      return null;
    }
  },
};

/** At launch: resume from the stored refresh token, or show the welcome screen. */
export async function restoreSession(): Promise<void> {
  if (!(await secure.get(keys.refreshToken))) {
    useSession.setState({ phase: 'signedOut', account: null });
    return;
  }
  useSession.setState({ phase: 'loading' });
  try {
    await refreshSession();
  } catch (error) {
    if (!(error instanceof ApiError) || error.status === 0 || error.status >= 500) {
      useSession.setState({ phase: 'offline' });
    }
  }
}

/** After sign-up, sign-in, reset or OAuth: keep the tokens and enter the app. */
export async function startSession(session: Session): Promise<void> {
  await store(session);
  useSession.setState({ phase: 'signedIn', account: session.account });
}

export function updateAccount(account: Account): void {
  useSession.setState({ account });
}

/** Ends the session here (or everywhere). Local state is cleared even if the API can't be reached. */
export async function endSession(
  signOut: (everywhere: boolean) => Promise<unknown>,
  everywhere = false,
): Promise<void> {
  try {
    await signOut(everywhere);
  } catch {
    // The server-side session expires on its own; never leave the person stuck signed in.
  } finally {
    await clear();
  }
}

/** Test hook: reset module state between tests. */
export function resetSessionForTests(): void {
  accessToken = null;
  refreshing = null;
  useSession.setState({ phase: 'loading', account: null });
}
