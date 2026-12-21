import { useMutation } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';

import { endSession } from '@/features/auth/public';
import { api } from '@/lib/api';
import { Dialog } from '@/ui';

export const DELETION_GRACE_DAYS = 14; // server setting; a proposal pending legal review

/** "Delete account" (V3 p. 27): explains the grace period, then schedules deletion. Every session ends,
 * this one included, so the app returns to the welcome screen. */
export function DeleteAccountDialog({
  visible,
  onClose,
  onFailed,
}: {
  visible: boolean;
  onClose: () => void;
  onFailed: (error: unknown) => void;
}) {
  const { t } = useTranslation();
  const remove = useMutation({
    mutationFn: async () => {
      await api.requestDeletion();
      await endSession(async () => undefined); // already ended server-side; clear this device
    },
    onError: onFailed,
  });
  return (
    <Dialog
      visible={visible}
      title={t('safety.deletion.title')}
      message={`${t('safety.deletion.intro', { days: DELETION_GRACE_DAYS })}\n\n${t('safety.deletion.what')}`}
      confirmLabel={t('safety.deletion.confirm')}
      onConfirm={() => {
        onClose();
        remove.mutate();
      }}
      cancelLabel={t('safety.deletion.cancel')}
      onCancel={onClose}
      destructive
      testID="delete-dialog"
    />
  );
}
