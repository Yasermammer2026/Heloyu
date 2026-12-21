import { ApiError, type ConsentKind, type ReportBody, type SupportTopic } from '@heloyu/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { updateAccount } from '@/features/auth/public';
import { api } from '@/lib/api';
import { env } from '@/lib/env';

export const BLOCKS_KEY = ['blocks'] as const;
export const RESTRICTION_KEY = ['restriction'] as const;
export const CONSENTS_KEY = ['consents'] as const;
export const EXPORT_KEY = ['export'] as const;
export const DELETION_KEY = ['deletion'] as const;

/** When the server says the account changed state (restricted, or deletion scheduled elsewhere), reload it:
 * the app layout then shows the one screen that state allows. */
export function watchAccountStatus(error: unknown): void {
  if (
    error instanceof ApiError &&
    (error.code === 'account_restricted' || error.code === 'deletion_pending')
  ) {
    api
      .me()
      .then(updateAccount)
      .catch(() => undefined);
  }
}

// --- blocks and reports (V3 p. 19 pattern) --------------------------------------------------------
export function useBlocks(enabled = true) {
  return useQuery({ queryKey: BLOCKS_KEY, queryFn: () => api.blocks(), enabled });
}

export function useBlock() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) => api.block(userId),
    onSuccess: () => client.invalidateQueries({ queryKey: BLOCKS_KEY }),
  });
}

export function useUnblock() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) => api.unblock(userId),
    onSuccess: () => client.invalidateQueries({ queryKey: BLOCKS_KEY }),
  });
}

export function useReport() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: ReportBody) => api.report(body),
    onSuccess: (_report, body) => {
      if (body.also_block) void client.invalidateQueries({ queryKey: BLOCKS_KEY });
    },
  });
}

// --- restriction, appeal, support ------------------------------------------------------------------
export function useRestriction() {
  return useQuery({ queryKey: RESTRICTION_KEY, queryFn: () => api.restriction() });
}

export function useAppeal() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (message: string) => api.appeal(message),
    onSuccess: (restriction) => client.setQueryData(RESTRICTION_KEY, restriction),
  });
}

export function useAskSupport() {
  return useMutation({
    mutationFn: (body: { topic: SupportTopic; message: string }) => api.askSupport(body),
  });
}

// --- consents, export, deletion (V3 p. 27) ---------------------------------------------------------
export function useConsents(enabled: boolean) {
  return useQuery({ queryKey: CONSENTS_KEY, queryFn: () => api.consents(), enabled });
}

export function useRevokeConsent() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (kind: ConsentKind) => api.revokeConsent(kind),
    onSuccess: (consents) => {
      client.setQueryData(CONSENTS_KEY, consents);
      void client.invalidateQueries({ queryKey: ['settings'] }); // Spark follows its consent
    },
  });
}

/** Polls while the export is being prepared. */
export function useExport(enabled: boolean) {
  return useQuery({
    queryKey: EXPORT_KEY,
    queryFn: () => api.exportStatus(),
    enabled,
    refetchInterval: (query) => (query.state.data?.status === 'pending' ? 1500 : false),
  });
}

export function useRequestExport() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api.requestExport(),
    onSuccess: (status) => {
      client.setQueryData(EXPORT_KEY, status);
      void client.invalidateQueries({ queryKey: EXPORT_KEY });
    },
  });
}

/** A one-time link, opened in the browser (the app needs no file access). */
export async function exportDownloadUrl(): Promise<string> {
  const link = await api.exportLink();
  return `${env.apiUrl.replace(/\/+$/, '')}${link.path}`;
}

export function useDeletion(enabled = true) {
  return useQuery({ queryKey: DELETION_KEY, queryFn: () => api.deletion(), enabled });
}
