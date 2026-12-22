import type {
  MyProfile,
  Photo,
  Settings,
  SettingsBody,
  VisibilityField,
  VisibilityTier,
} from '@heloyu/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';

import { api } from '@/lib/api';
import { useTextScale } from '@/ui';

export const PROFILE_KEY = ['my-profile'] as const;
export const SETTINGS_KEY = ['settings'] as const;
export const previewKey = (viewer: 'match' | 'close') => ['profile-preview', viewer] as const;

/** The person's own profile: every line with who sees it (V3 p. 27). */
export function useMyProfile() {
  return useQuery({ queryKey: PROFILE_KEY, queryFn: () => api.myProfile() });
}

export function useSettings() {
  return useQuery({ queryKey: SETTINGS_KEY, queryFn: () => api.settings() });
}

export function usePreview(viewer: 'match' | 'close', enabled: boolean) {
  return useQuery({ queryKey: previewKey(viewer), queryFn: () => api.previewProfile(viewer), enabled });
}

/** Who sees one line. The pill changes at once; a failed save puts it back. */
export function useSetVisibility() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ field, tier }: { field: VisibilityField; tier: VisibilityTier }) =>
      api.setVisibility(field, tier),
    onMutate: async ({ field, tier }) => {
      await client.cancelQueries({ queryKey: PROFILE_KEY });
      const before = client.getQueryData<MyProfile>(PROFILE_KEY);
      if (before) {
        client.setQueryData<MyProfile>(
          PROFILE_KEY,
          field === 'photo'
            ? { ...before, photo_visibility: tier }
            : {
                ...before,
                lines: before.lines.map((line) =>
                  line.field === field ? { ...line, visibility: tier } : line,
                ),
              },
        );
      }
      return { before };
    },
    onError: (_error, _vars, context) => {
      if (context?.before) client.setQueryData(PROFILE_KEY, context.before);
    },
    onSuccess: (profile) => {
      client.setQueryData(PROFILE_KEY, profile);
      void client.invalidateQueries({ queryKey: ['profile-preview'] });
    },
  });
}

/** Partial settings change. Switches move at once; a failed save puts them back. */
export function useUpdateSettings() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: SettingsBody) => api.updateSettings(body),
    onMutate: async (body) => {
      await client.cancelQueries({ queryKey: SETTINGS_KEY });
      const before = client.getQueryData<Settings>(SETTINGS_KEY);
      if (before) client.setQueryData<Settings>(SETTINGS_KEY, { ...before, ...body } as Settings);
      return { before };
    },
    onError: (_error, _body, context) => {
      if (context?.before) client.setQueryData(SETTINGS_KEY, context.before);
    },
    onSuccess: (settings) => client.setQueryData(SETTINGS_KEY, settings),
  });
}

/** Applies the saved "Larger text" choice across the app once the settings are known. */
export function useApplyTextSize(enabled: boolean) {
  const settings = useQuery({ queryKey: SETTINGS_KEY, queryFn: () => api.settings(), enabled });
  const setLarger = useTextScale((state) => state.setLarger);
  const larger = settings.data?.larger_text;
  useEffect(() => {
    if (larger !== undefined) setLarger(larger);
  }, [larger, setLarger]);
}

/** A picked picture, as React Native's FormData sends a local file. */
export type PickedPhoto = { uri: string; mimeType?: string | null; fileName?: string | null };

const photoKey = (photo: Photo) => ['my-photo', photo.updated_at] as const;

/** ArrayBuffer → base64 without Node's Buffer (Hermes has btoa). */
function toBase64(bytes: ArrayBuffer): string {
  const view = new Uint8Array(bytes);
  let binary = '';
  for (let start = 0; start < view.length; start += 0x8000) {
    binary += String.fromCharCode(...view.subarray(start, start + 0x8000));
  }
  return btoa(binary);
}

/** The person's own photo as a data URI. It is private, so it comes through the API with their token
 * (never a public URL); the cache key changes whenever the photo does. */
export function usePhotoUri(photo: Photo | null) {
  return useQuery({
    queryKey: photo ? photoKey(photo) : ['my-photo', 'none'],
    queryFn: async () => `data:image/webp;base64,${toBase64(await api.photo())}`,
    enabled: photo !== null,
    staleTime: Infinity,
  });
}

export function useUploadPhoto() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (picked: PickedPhoto) => {
      const form = new FormData();
      const type = picked.mimeType ?? 'image/jpeg';
      // React Native's FormData takes a { uri, name, type } file descriptor.
      form.append('photo', { uri: picked.uri, name: picked.fileName ?? 'photo', type } as unknown as Blob);
      return api.uploadPhoto(form);
    },
    onSuccess: (photo) => {
      const before = client.getQueryData<MyProfile>(PROFILE_KEY);
      if (before) client.setQueryData<MyProfile>(PROFILE_KEY, { ...before, photo });
    },
  });
}

export function useRemovePhoto() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api.deletePhoto(),
    onSuccess: () => {
      const before = client.getQueryData<MyProfile>(PROFILE_KEY);
      if (before) client.setQueryData<MyProfile>(PROFILE_KEY, { ...before, photo: null });
      client.removeQueries({ queryKey: ['my-photo'] });
    },
  });
}
