import type { QuestionCode } from '@heloyu/api-client';
import Storage from 'expo-sqlite/kv-store';

import { onSessionEnd } from '@/features/auth/public';

/**
 * Words typed while the server can't be reached ("Kept on this phone"). One entry per account and
 * question, removed once the server has them and on sign-out; never sent anywhere else.
 */
const PREFIX = 'question-draft:';

const keyOf = (accountId: string, code: QuestionCode) => `${PREFIX}${accountId}:${code}`;

export function keepOnPhone(accountId: string, code: QuestionCode, text: string): void {
  Storage.setItemSync(keyOf(accountId, code), text);
}

export function keptOnPhone(accountId: string, code: QuestionCode): string | null {
  return Storage.getItemSync(keyOf(accountId, code));
}

export function forgetOnPhone(accountId: string, code: QuestionCode): void {
  Storage.removeItemSync(keyOf(accountId, code));
}

/** Every kept draft of one account (sign-out), or of everyone when no account is given. */
export function forgetAllOnPhone(accountId?: string): void {
  const prefix = accountId ? `${PREFIX}${accountId}:` : PREFIX;
  for (const key of Storage.getAllKeysSync()) if (key.startsWith(prefix)) Storage.removeItemSync(key);
}

onSessionEnd((accountId) => forgetAllOnPhone(accountId));
