import { ApiError, type Room } from '@heloyu/api-client';
import { useTranslation } from 'react-i18next';
import { useMatching, useSetBreak } from '../data';

export function useReturn(room: Room) {
  const { t } = useTranslation();
  const matching = useMatching();
  const change = useSetBreak(room.id);
  const code = change.error instanceof ApiError ? change.error.code : null;
  const error =
    code === 'answer_introduction'
      ? t('people.room.answerFirst')
      : code === 'partner_active' && matching.data
        ? t('people.room.breakFull', { count: matching.data.partner_limit })
        : t('people.failed');
  const label = room.ready
    ? t('people.room.withdraw')
    : room.partner_ready
      ? t('people.room.alsoReady')
      : t('people.room.back');
  return {
    change,
    matching,
    label,
    error,
    canRespond: room.on_break || room.ready || room.partner_ready,
    respond: () => change.mutate(room.ready ? 'withdraw' : false),
  };
}
