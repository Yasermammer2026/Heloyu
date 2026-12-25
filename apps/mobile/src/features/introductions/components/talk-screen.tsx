import { circleTitle, CircleAction } from './circle-summary';
import type { RoomListItem } from '@heloyu/api-client';
import { color, radius, size, space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import {
  Button,
  PersonBubble,
  Screen,
  ScreenState,
  Skeleton,
  Text,
  mirrorStyle,
  seatTone,
  useNavBarSpace,
} from '@/ui';
import { ChevronRight, VolumeX } from '@/ui/icons';
import { ConversationArt } from '@/ui/illustrations';

import { useMatching, useRooms } from '../data';
import { isolated, nameOf } from '../people';

/** Talk (brief 5.3.11): the real rooms as large, easy rows with people's bubbles. Partners come first, the
 * ones on a break quieter after the others (CIR-10; the server orders them), then circles. */
export function TalkScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const rooms = useRooms();
  const matching = useMatching();
  const partner = matching.data?.formats.find((f) => f.format === 'partner');
  const navSpace = useNavBarSpace();

  let body;
  if (rooms.isPending) {
    body = (
      <View style={styles.list} testID="talk-loading">
        <Skeleton height={88} radius={radius.lg} />
        <Skeleton height={88} radius={radius.lg} />
      </View>
    );
  } else if (rooms.isError) {
    body = <ScreenState kind="error" onRetry={() => void rooms.refetch()} />;
  } else if (rooms.data.length === 0) {
    body = (
      <View style={styles.empty} testID="talk-empty">
        <ConversationArt width={180} />
        <Text variant="headline" align="center">
          {t('people.talk.emptyTitle')}
        </Text>
        <Text tone="muted" align="center">
          {t('people.talk.emptyBody')}
        </Text>
        <Button
          label={t('people.talk.meet')}
          variant="you"
          onPress={() => router.push('/finding')}
          testID="talk-meet"
        />
      </View>
    );
  } else {
    body = (
      <View style={styles.list}>
        {rooms.data.map((room) => (
          <RoomRow key={room.id} room={room} onPress={() => router.push(`/room/${room.id}`)} />
        ))}
      </View>
    );
  }
  return (
    <Screen testID="talk-screen">
      <Text variant="display" accessibilityRole="header">
        {t('people.talk.title')}
      </Text>
      {body}
      <CircleAction matching={matching.data} rooms={rooms.data} />
      {partner?.state === 'matched' && !partner.introduction && matching.data ? (
        partner.room_for_another ? (
          <Button
            testID="talk-meet-new"
            variant="ghost"
            label={t('people.home.meetNewPartner')}
            onPress={() => router.push('/finding?format=partner')}
          />
        ) : (
          <Text tone="muted">
            {partner.at_cap
              ? t('people.home.atCap')
              : t('people.finding.partnerBreakLimit', { count: matching.data.partner_limit })}
          </Text>
        )
      ) : null}
      <View style={{ height: navSpace }} />
    </Screen>
  );
}

function RoomRow({ room, onPress }: { room: RoomListItem; onPress: () => void }) {
  const { t } = useTranslation();
  const partner = room.kind === 'partner';
  const resting = partner && (room.on_break || room.partner_on_break);
  const names = room.others.map((person) => nameOf(person, '·'));
  const title = partner
    ? isolated(names[0] ?? '')
    : room.context.circle_kind
      ? circleTitle(room, t)
      : t('people.talk.circle');
  const detail = partner
    ? room.on_break
      ? t('people.talk.myBreak')
      : room.partner_on_break
        ? t('people.talk.theirBreak')
        : t('people.talk.partner')
    : names.map(isolated).join(', ');
  // The bubbles are decorative, so a test person's label is spoken with the name.
  const spoken = room.others.map((person, index) => {
    const name = isolated(names[index] ?? '');
    return person.test ? t('ui.testPersonLabel', { name }) : name;
  });
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={[
        partner ? spoken[0] : title,
        partner ? detail : spoken.join(', '),
        room.muted ? t('people.talk.muted') : '',
      ]
        .filter(Boolean)
        .join(', ')}
      onPress={onPress}
      testID={`talk-room-${room.id}`}
      style={({ pressed }) => [styles.row, resting && styles.resting, pressed && styles.pressed]}>
      <View style={styles.bubbles}>
        {room.others.slice(0, 3).map((person, index) => (
          <PersonBubble
            key={person.user_id}
            name={nameOf(person, '·')}
            tone={partner ? 'partner' : seatTone(index + 1, true)}
            size={partner ? 56 : 40}
            test={person.test}
            decorative
            style={index > 0 ? styles.overlap : undefined}
          />
        ))}
      </View>
      <View style={styles.flex}>
        <Text variant="bodyStrong" numberOfLines={partner ? 1 : undefined}>
          {title}
        </Text>
        <Text variant="note" tone="muted" numberOfLines={1}>
          {detail}
        </Text>
      </View>
      {room.muted ? <VolumeX color={color.textMuted} size={size.icon} accessibilityElementsHidden /> : null}
      <View style={mirrorStyle()}>
        <ChevronRight color={color.textMuted} size={size.icon} />
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  list: { gap: space.sm, marginTop: space.md },
  empty: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: space.sm,
    paddingVertical: space.xxl,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    padding: space.md,
    minHeight: 88,
    borderRadius: radius.lg,
    backgroundColor: color.surface,
    borderWidth: 1,
    borderColor: color.border,
  },
  resting: { backgroundColor: color.surfaceMuted, borderColor: color.surfaceMuted },
  bubbles: { flexDirection: 'row', alignItems: 'center' },
  overlap: { marginStart: -space.md },
  pressed: { opacity: 0.85 },
  flex: { flex: 1 },
});
