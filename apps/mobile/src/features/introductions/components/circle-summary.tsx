import type { Matching, RoomListItem } from '@heloyu/api-client';
import { useRouter } from 'expo-router';
import type { TFunction } from 'i18next';
import { useTranslation } from 'react-i18next';
import { languageLabel } from '@/lib/language-label';
import { Button, Text } from '@/ui';
export function circleTitle(room: Pick<RoomListItem, 'context' | 'member_count'>, t: TFunction) {
  const { language_code, second_language_code } = room.context;
  const name = (code: string) => languageLabel({ code, name: code }, t);
  const first = name(language_code);
  const kind = second_language_code
    ? t('people.finding.exchangeTitle', { first, second: name(second_language_code) })
    : t('people.finding.sameTitle', { first });
  return kind + ' · ' + t('people.finding.members', { count: room.member_count });
}
export function CircleAction({ matching, rooms }: { matching?: Matching; rooms?: RoomListItem[] }) {
  const router = useRouter();
  const { t } = useTranslation();
  const state = matching?.formats.find((f) => f.format === 'circle');
  if (!matching || state?.state !== 'matched' || state.introduction) return null;
  if (state.at_cap)
    return (
      <Text tone="muted" testID="circle-max">
        {t('people.finding.circleMax', { count: matching.circle_limit })}
      </Text>
    );
  if (!state.room_for_another) return null;
  const exchange = rooms?.some((r) => r.kind === 'circle' && r.context.circle_kind === 'same_language');
  return (
    <Button
      testID="join-another-circle"
      variant="ghost"
      label={t(exchange ? 'people.finding.exchangeSearch' : 'people.finding.another')}
      onPress={() => router.push('/finding?format=circle')}
    />
  );
}
