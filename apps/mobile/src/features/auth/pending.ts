import type { RegisterBody } from '@heloyu/api-client';
import { create } from 'zustand';

/**
 * The sign-up form, kept in memory only (never stored) between "Create account" and the code screen,
 * so "Send a new code" can repeat the request. Cleared once the code is accepted.
 */
export const usePendingRegistration = create<{ body: RegisterBody | null }>(() => ({ body: null }));
