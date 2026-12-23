import type { Room, RoomMember } from '@heloyu/api-client';
import { ApiError } from '@heloyu/api-client';
import { color, radius, space, type PersonTone } from '@heloyu/design-tokens';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { useAppLanguage } from '@/features/auth/use-language';
import {
  Button,
  CircleSeats,
  HelloBubble,
  IconButton,
  PairHero,
  PersonBubble,
  Screen,
  ScreenState,
  Skeleton,
  Text,
  Toggle,
  seatTone,
} from '@/ui';
import { ChevronLeft, Shield, VolumeX } from '@/ui/icons';

import { useRoom, useRoomPhoto, useSetClose } from '../data';
import { isolated, nameOf } from '../people';
import { YourCallSheet } from './your-call-sheet';

/** A member's local time, only ever given when both chose to show it. */
function localTime(zone: string, language: string): string | null {
  try {
    return new Intl.DateTimeFormat(language, { hour: 'numeric', minute: '2-digit', timeZone: zone }).format(
      new Date(),
    );
  } catch {
    return null;
  }
}

/** Room (V3 pp. 14, 16; brief 5.3.10): people as they allow, their hellos, an opening question, and an
 * honest line that messages come next. The shield opens "Your call". */
export function RoomScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useTranslation();
  const router = useRouter();
  const language = useAppLanguage();
  const room = useRoom(id ?? '', language);
  const back = () => (router.canGoBack() ? router.back() : router.replace('/talk'));

  if (room.isPending) {
    return (
      <Screen testID="room-loading">
        <Skeleton height={200} radius={radius.lg} />
        <Skeleton height={96} radius={radius.lg} />
        <Skeleton height={120} radius={radius.lg} />
      </Screen>
    );
  }
  if (room.isError) {
    const gone = room.error instanceof ApiError && room.error.status === 404;
    return (
      <Screen scroll={false} testID="room-screen">
        {gone ? (
          <View style={styles.gone} testID="room-gone">
            <Text variant="headline" align="center" accessibilityRole="alert">
              {t('people.room.gone')}
            </Text>
            <Text tone="muted" align="center">
              {t('people.room.goneBody')}
            </Text>
            <Button
              label={t('people.introduction.back')}
              variant="secondary"
              onPress={() => router.replace('/home')}
              testID="room-back-home"
            />
          </View>
        ) : (
          <ScreenState kind="error" onRetry={() => void room.refetch()} />
        )}
      </Screen>
    );
  }
  return <RoomBody room={room.data} onBack={back} />;
}

function RoomBody({ room, onBack }: { room: Room; onBack: () => void }) {
  const { t } = useTranslation();
  const router = useRouter();
  const [yourCall, setYourCall] = useState(false);
  const partner = room.kind === 'partner';
  const me = room.members.find((member) => member.me);
  const others = room.members.filter((member) => !member.me);
  const myName = me ? nameOf(me.person, t('people.home.greetingNoName')) : t('people.home.greetingNoName');
  const first = others[0];
  const title =
    partner && first
      ? t('people.room.partnerTitle', { name: isolated(nameOf(first.person, ' ')) })
      : t('people.room.circleTitle');
  const tone = partner ? 'partner' : 'plain';

  return (
    <Screen
      testID="room-screen"
      headerColor={partner ? color.partner : color.background}
      header={
        <View style={styles.header}>
          <View style={styles.headerRow}>
            <IconButton
              icon={ChevronLeft}
              accessibilityLabel={t('ui.back')}
              onPress={onBack}
              tone={tone}
              mirrored
              testID="room-back"
            />
            <IconButton
              icon={Shield}
              accessibilityLabel={t('people.room.safety')}
              onPress={() => setYourCall(true)}
              tone={tone}
              testID="room-shield"
            />
          </View>
          {partner && first ? (
            <PairHero
              me={{ name: myName, tone: 'you' }}
              them={{ name: nameOf(first.person, ' '), tone: 'partner', test: first.person.test }}
              size={88}
              entrance="none"
            />
          ) : (
            <CircleSeats
              seats={[
                { name: myName, tone: 'you' },
                ...others.map((member, index) => ({
                  name: nameOf(member.person, ' '),
                  tone: seatTone(index + 1, true),
                  test: member.person.test,
                })),
              ]}
              capacity={room.capacity}
              size={88}
              accessibilityLabel={t('people.circle.label', { count: room.member_count })}
            />
          )}
          <Text
            variant="title"
            tone={partner ? 'inverse' : 'default'}
            align="center"
            accessibilityRole="header"
            testID="room-title">
            {title}
          </Text>
          <Text variant="note" tone={partner ? 'inverse' : 'muted'} align="center">
            {t('people.room.members', { count: room.member_count })}
          </Text>
        </View>
      }>
      {room.muted ? (
        <View style={styles.muted} testID="room-muted">
          <VolumeX color={color.textMuted} size={20} />
          <Text variant="note" tone="muted" style={styles.flex}>
            {t('people.room.muted')}
          </Text>
        </View>
      ) : null}

      <View style={styles.members}>
        {others.map((member, index) => (
          <MemberCard
            key={member.person.user_id}
            room={room}
            member={member}
            tone={partner ? 'partner' : seatTone(index + 1, true)}
          />
        ))}
      </View>

      <View style={styles.question} testID="room-opening-question">
        <Text variant="overline">{t('people.room.openingTitle')}</Text>
        <Text variant="headline">{room.opening_question.text}</Text>
      </View>

      <Text tone="muted" align="center" style={styles.next} testID="room-next">
        {t('people.room.nextLine')}
      </Text>

      <YourCallSheet
        visible={yourCall}
        room={room}
        onClose={() => setYourCall(false)}
        onGone={() => {
          setYourCall(false);
          router.replace('/home');
        }}
      />
    </Screen>
  );
}

function MemberCard({ room, member, tone }: { room: Room; member: RoomMember; tone: PersonTone }) {
  const { t, i18n } = useTranslation();
  const setClose = useSetClose(room.id);
  const name = nameOf(member.person, t('people.home.greetingNoName'));
  const photo = useRoomPhoto(room.id, member.person.user_id, member.person.photo_shown);
  const time = member.time_zone ? localTime(member.time_zone, i18n.language) : null;
  const closeOn = t('people.room.closeOn', { name: isolated(name) });
  const closeOff = t('people.room.closeOff', { name: isolated(name) });
  return (
    <View style={styles.member} testID={`room-member-${member.person.user_id}`}>
      <View style={styles.memberRow}>
        <PersonBubble name={name} tone={tone} size={56} imageUri={photo.data} test={member.person.test} />
        <View style={styles.flex}>
          <Text variant="bodyStrong">{isolated(name)}</Text>
          {member.learning ? (
            <Text variant="note" tone="muted">
              {t('people.room.learning', {
                language:
                  member.learning.code === room.language.code
                    ? room.language.native_name
                    : member.learning.code.toUpperCase(),
                level: t(`onboarding.languages.level.${member.learning.level ?? 'unknown'}`),
              })}
            </Text>
          ) : null}
          {time ? (
            <Text variant="note" tone="muted" testID="room-member-time">
              {t('people.room.localTime', { time })}
            </Text>
          ) : null}
        </View>
      </View>
      {member.person.hello ? (
        <HelloBubble text={member.person.hello} tone={tone} author={name} />
      ) : (
        <Text variant="note" tone="muted">
          {t('people.room.noHello')}
        </Text>
      )}
      {member.person.lines.map((line) => (
        <View key={line.field} style={styles.line} testID={`room-line-${line.field}`}>
          <Text variant="overline" tone="muted">
            {t(`profile.lines.${line.field}`, { defaultValue: line.field })}
          </Text>
          <Text variant="bodyStrong">{line.value}</Text>
        </View>
      ))}
      <View style={styles.closeRow}>
        <View style={styles.flex}>
          <Text variant="label">{member.close ? closeOn : closeOff}</Text>
          <Text variant="note" tone="muted">
            {t('people.room.closeHint')}
          </Text>
        </View>
        <Toggle
          accessibilityLabel={closeOff}
          value={member.close}
          disabled={setClose.isPending}
          onValueChange={(close) => setClose.mutate({ userId: member.person.user_id, close })}
          testID={`room-close-${member.person.user_id}`}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  header: { gap: space.sm, alignItems: 'center' },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignSelf: 'stretch',
    marginHorizontal: -space.sm,
  },
  muted: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    backgroundColor: color.surfaceMuted,
    borderRadius: radius.md,
    padding: space.sm + space.xs,
  },
  members: { gap: space.xl },
  member: { gap: space.sm },
  line: { gap: space.xxs },
  closeRow: { flexDirection: 'row', alignItems: 'center', gap: space.md, paddingTop: space.xs },
  memberRow: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  question: {
    gap: space.xs,
    padding: space.lg,
    borderRadius: radius.lg,
    backgroundColor: color.highlightSurface,
  },
  next: { paddingVertical: space.lg },
  gone: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: space.md, padding: space.lg },
  flex: { flex: 1 },
});
