import { ApiError } from '@heloyu/api-client';
import { space } from '@heloyu/design-tokens';
import * as ImagePicker from 'expo-image-picker';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Button, Sheet, Text } from '@/ui';
import { ImagePlus, Trash } from '@/ui/icons';

import { useRemovePhoto, useUploadPhoto } from '../data';
import { profileError } from '../errors';

type PhotoSheetProps = {
  visible: boolean;
  hasPhoto: boolean;
  onClose: () => void;
  /** After a new photo is saved: the screen asks who may see it (brief §2.2). */
  onUploaded?: () => void;
};

/** Optional profile photo: pick one from the library (no camera or storage permission on Android's
 * photo picker), or remove it. The server checks, shrinks and strips it before anyone can see it. */
export function PhotoSheet({ visible, hasPhoto, onClose, onUploaded }: PhotoSheetProps) {
  const { t } = useTranslation();
  const upload = useUploadPhoto();
  const remove = useRemovePhoto();
  const [problem, setProblem] = useState<string | null>(null);

  function close() {
    setProblem(null);
    onClose();
  }

  function failed(error: unknown) {
    const reason = error instanceof ApiError ? error.code : '';
    const known: Record<string, string> = {
      too_large: t('profile.photo.tooLarge'),
      unsupported_type: t('profile.photo.unsupported'),
      unreadable: t('profile.photo.unreadable'),
      too_many_pixels: t('profile.photo.unreadable'),
    };
    setProblem(known[reason] ?? profileError(error, t));
  }

  async function choose() {
    setProblem(null);
    const picked = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      allowsEditing: true,
      aspect: [1, 1],
      quality: 0.9,
    });
    const asset = picked.canceled ? undefined : picked.assets[0];
    if (!asset) return;
    upload.mutate(asset, {
      onSuccess: () => {
        close();
        onUploaded?.();
      },
      onError: failed,
    });
  }

  const busy = upload.isPending || remove.isPending;
  return (
    <Sheet visible={visible} onClose={close} title={t('profile.photo.title')} testID="photo-sheet">
      <View style={styles.body}>
        <Text variant="note">{t('profile.photo.note')}</Text>
        {problem ? (
          <Text tone="danger" accessibilityRole="alert" testID="photo-error">
            {problem}
          </Text>
        ) : null}
        <Button
          label={hasPhoto ? t('profile.photo.change') : t('profile.photo.add')}
          icon={ImagePlus}
          loading={upload.isPending}
          disabled={busy}
          onPress={() => void choose()}
          fullWidth
          testID="photo-choose"
        />
        {hasPhoto ? (
          <Button
            label={t('profile.photo.remove')}
            icon={Trash}
            variant="ghost"
            loading={remove.isPending}
            disabled={busy}
            onPress={() => remove.mutate(undefined, { onSuccess: close, onError: failed })}
            fullWidth
            testID="photo-remove"
          />
        ) : null}
      </View>
    </Sheet>
  );
}

const styles = StyleSheet.create({ body: { gap: space.md } });
