import { circleTitle } from './circle-summary';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { languageLabel, levelLabel } from '@/lib/language-label';
import { PublishedProfile, PersonLines } from '@/features/profile';
import type { Room, RoomMember } from '@heloyu/api-client';
import { ApiError } from '@heloyu/api-client';
import { color, radius, space, type PersonTone } from '@heloyu/design-tokens';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View, type ScrollViewInstance } from 'react-native';

import { useAppLanguage } from '@/features/auth/use-language';
import {
  Button,
  CircleSeats,
  Card,
  Sheet,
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
import { ChevronLeft, Coffee, Shield, VolumeX } from '@/ui/icons';

import { useReturn } from './use-return';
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
  const scrollRef = useRef<ScrollViewInstance>(null);
  useEffect(() => {
    if (room.on_break || room.partner_on_break) scrollRef.current?.scrollTo({ y: 0, animated: false });
  }, [room.on_break, room.partner_on_break]);
  const [yourCall, setYourCall] = useState(false);
  const partner = room.kind === 'partner';
  const me = room.members.find((member) => member.me);
  const others = room.members.filter((member) => !member.me);
  const myName = me ? nameOf(me.person, t('people.home.greetingNoName')) : t('people.home.greetingNoName');
  const first = others[0];
  const title =
    partner && first
      ? t('people.room.partnerTitle', { name: isolated(nameOf(first.person, ' ')) })
      : room.context.circle_kind
        ? circleTitle(room, t)
        : t('people.room.circleTitle');
  const tone = partner ? 'partner' : 'plain';

  return (
    <Screen
      testID="room-screen"
      scrollRef={scrollRef}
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
              testID="room-pair"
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
      {partner && (room.on_break || room.partner_on_break) ? (
        <BreakLine room={room} name={first ? nameOf(first.person, ' ') : ''} />
      ) : null}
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

      {room.second_language ? (
        <Text variant="headline">
          {isolated(languageLabel(room.language, t))} · {isolated(languageLabel(room.second_language, t))}
        </Text>
      ) : null}
      {room.missing_language ? (
        <Text>
          {t('people.room.missing', {
            language: isolated(
              languageLabel({ code: room.missing_language, name: room.missing_language }, t),
            ),
          })}
        </Text>
      ) : null}
      <View style={styles.question} testID="room-opening-question">
        <Text variant="overline">{t('people.room.openingTitle')}</Text>
        {room.second_language ? (
          Object.entries(room.opening_translations ?? {}).map(([code, text]) => (
            <Text
              key={code}
              testID={'opening-' + code}
              variant="headline"
              style={{
                writingDirection: code === 'ar' ? 'rtl' : 'ltr',
                textAlign: code === 'ar' ? 'right' : 'left',
              }}>
              {text}
            </Text>
          ))
        ) : (
          <Text variant="headline">{room.opening_question.text}</Text>
        )}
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

/**
 * A calm line about a break (CIR-10): yours with readiness, or your partner's. Either way you may meet
 * someone new if you have a place. No countdown, no reminder, and nothing about anyone else's partners.
 */
function BreakLine({ room, name }: { room: Room; name: string }) {
  const { t } = useTranslation();
  const router = useRouter();
  const { matching, change: setBreak, label, error, canRespond, respond } = useReturn(room);
  const partnerState = matching.data?.formats.find((state) => state.format === 'partner');
  const canMeet = partnerState?.room_for_another ?? false;
  return (
    <View style={styles.rest} testID={room.on_break ? 'room-my-break' : 'room-their-break'}>
      <View style={styles.restRow}>
        <Coffee color={color.textMuted} size={20} />
        <Text tone="muted" style={styles.flex} accessibilityLiveRegion="polite" testID="room-break-text">
          {room.ready
            ? t('people.room.waiting', { name: isolated(name) })
            : room.partner_ready
              ? t('people.room.partnerReady', { name: isolated(name) })
              : room.on_break
                ? t('people.room.myBreak')
                : t('people.room.theirBreak', { name: isolated(name) })}
        </Text>
      </View>
      {setBreak.isError ? (
        <Text variant="note" tone="danger" accessibilityRole="alert" testID="room-break-error">
          {error}
        </Text>
      ) : null}
      <View style={styles.restActions}>
        {canRespond ? (
          <Button
            label={label}
            variant="secondary"
            loading={setBreak.isPending}
            onPress={respond}
            testID="room-break-back"
          />
        ) : null}
        {canMeet ? (
          <Button
            label={t('people.room.meetNew')}
            variant="ghost"
            onPress={() => router.push('/finding?format=partner')}
            testID="room-break-meet"
          />
        ) : null}
      </View>
    </View>
  );
}

function MemberCard({ room, member, tone }: { room: Room; member: RoomMember; tone: PersonTone }) {
  const { t, i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const setClose = useSetClose(room.id);
  const name = nameOf(member.person, t('people.home.greetingNoName'));
  const photo = useRoomPhoto(room.id, member.person.user_id, member.person.photo_shown);
  const code = member.learning?.code ?? '';
  const locale = useAppLanguage();
  const detail = useQuery({
    queryKey: ['language', code, locale],
    queryFn: () => api.language(code, locale),
    enabled: !!code && code !== room.language.code && !['ar', 'en'].includes(code),
  });
  const learningName = code
    ? languageLabel(code === room.language.code ? room.language : { code, name: detail.data?.name ?? '' }, t)
    : null;
  const time = member.time_zone ? localTime(member.time_zone, i18n.language) : null;
  const closeOn = t('people.room.closeOn', { name: isolated(name) });
  const closeOff = t('people.room.closeOff', { name: isolated(name) });
  const learning =
    member.learning && learningName
      ? t('people.room.learning', { language: learningName, level: levelLabel(member.learning.level, t) })
      : null;
  const label = [
    t('people.room.view', { name: isolated(name) }),
    learning,
    member.person.hello,
    member.person.test ? t('ui.testPersonLabel', { name }) : null,
    time ? t('people.room.localTime', { time }) : null,
  ]
    .filter(Boolean)
    .join('. ');
  return (
    <>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={label}
        onPress={() => setOpen(true)}
        testID={`room-member-${member.person.user_id}`}>
        <Card style={styles.member}>
          <View style={styles.memberRow}>
            <PersonBubble
              decorative
              name={name}
              tone={tone}
              size={56}
              imageUri={photo.data}
              test={member.person.test}
            />
            <View style={styles.flex}>
              <Text variant="bodyStrong">{isolated(name)}</Text>
              {learning ? (
                <Text variant="note" tone="muted">
                  {learning}
                </Text>
              ) : null}
              {time ? (
                <Text variant="note" tone="muted" testID="room-member-time">
                  {t('people.room.localTime', { time })}
                </Text>
              ) : null}
            </View>
          </View>
          {member.person.hello ? <Text>{member.person.hello}</Text> : null}
        </Card>
      </Pressable>
      {open ? (
        <Sheet visible title={isolated(name)} testID="room-person" onClose={() => setOpen(false)}>
          <View style={styles.member}>
            {learning ? <Text variant="note">{learning}</Text> : null}
            <PublishedProfile expanded sections={member.person.approved_page} name={name} />
            <PersonLines lines={member.person.lines} place="room" language={learningName} />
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
            {setClose.isError ? (
              <Text tone="danger" accessibilityRole="alert">
                {t('people.failed')}
              </Text>
            ) : null}
          </View>
        </Sheet>
      ) : null}
    </>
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
  rest: {
    gap: space.sm,
    backgroundColor: color.surfaceMuted,
    borderRadius: radius.md,
    padding: space.sm + space.xs,
  },
  restRow: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  restActions: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  members: { gap: space.sm },
  member: { gap: space.sm },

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
