import { circleTitle, CircleAction } from '@/features/introductions/components/circle-summary';
import type { FormatState, RoomListItem } from '@heloyu/api-client';
import { color, elevation, radius, size, space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { campusActive, useCampus } from '@/features/campus';
import { isolated, nameOf, useHello, useMatching, useRooms } from '@/features/introductions';
import { useOnboarding } from '@/features/onboarding';
import { useMyProfile, useSettings } from '@/features/profile';
import { useQuestions } from '@/features/questions';
import { languageLabel } from '@/lib/language-label';
import { devToolsEnabled } from '@/lib/dev-tools';
import {
  Button,
  CircleSeats,
  PairHero,
  PersonBubble,
  Screen,
  ScreenState,
  Skeleton,
  Text,
  WaitingRings,
  mirrorStyle,
  seatTone,
  useNavBarSpace,
} from '@/ui';
import { ChevronRight, Coffee, GraduationCap, MessageCircle, type IconComponent } from '@/ui/icons';

type Hero =
  | { kind: 'notReady' }
  | { kind: 'unavailable' }
  | { kind: 'introduction'; state: FormatState }
  | { kind: 'partner'; room: RoomListItem }
  | { kind: 'circle'; room: RoomListItem }
  | { kind: 'looking'; state: FormatState }
  | { kind: 'paused'; state: FormatState }
  | { kind: 'meet' };

/**
 * People, the home screen (V3 pp. 12–13, brief 5.3.8): "Hi Lina" and one large hero card for the most
 * important thing now (a waiting introduction, else your partner, else your circle, else looking, else
 * a partner on a break, else "Meet someone"). Everything else sits smaller and quieter below: all
 * partners, active ones first and the ones on a break quieter (CIR-10).
 */
export function HomeScreen() {
  const { t } = useTranslation();
  const router = useRouter();
  const navSpace = useNavBarSpace();
  const profile = useMyProfile();
  const matching = useMatching();
  const rooms = useRooms();
  const questions = useQuestions();
  const campus = useCampus();
  const hello = useHello();
  const settings = useSettings();

  if (profile.isError && !profile.data) {
    return (
      <Screen scroll={false} testID="home-screen">
        <ScreenState kind="error" onRetry={() => void profile.refetch()} />
      </Screen>
    );
  }
  const name = profile.data?.display_name ?? null;
  const formats = matching.data?.formats ?? [];
  const partnerRooms = (rooms.data ?? [])
    .filter((room) => room.kind === 'partner')
    .sort((a, b) => Number(isResting(a)) - Number(isResting(b)));
  const circles = rooms.data?.filter((room) => room.kind === 'circle') ?? [];
  const circleRoom = circles[0];
  const hero = pickHero(matching.data, partnerRooms, circleRoom, questions.data?.ready_for_matching ?? true);
  const group = partnerRooms.filter((r) => !isResting(r)).length >= 2;
  const partnerState = formats.find((state) => state.format === 'partner');
  const membership = campus.data && campusActive(campus.data) ? campus.data.membership : null;
  const paused = settings.data?.matching_paused ?? false;

  return (
    <Screen testID="home-screen">
      <View style={styles.top}>
        {profile.isPending ? (
          <Skeleton width="60%" height={40} testID="home-greeting-loading" />
        ) : (
          <Text variant="display" accessibilityRole="header" testID="home-greeting" style={styles.flex}>
            {name ? t('people.home.greeting', { name: isolated(name) }) : t('people.home.greetingNoName')}
          </Text>
        )}
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t('people.home.avatar')}
          onPress={() => router.push('/profile')}
          hitSlop={space.xs}
          testID="open-profile">
          <PersonBubble name={name ?? '·'} tone="you" size={size.avatar} decorative />
        </Pressable>
      </View>

      {matching.isPending || rooms.isPending ? (
        <Skeleton height={320} radius={radius.lg} testID="home-hero-loading" />
      ) : (group && hero.kind === 'partner') || (circles.length > 1 && hero.kind === 'circle') ? null : (
        <HeroCard hero={hero} myName={name ?? ''} />
      )}

      <View style={styles.quiet}>
        {group ? (
          <Text variant="headline" accessibilityRole="header" testID="home-partners">
            {t('people.finding.group')}
          </Text>
        ) : null}
        {partnerRooms
          .filter((room) => group || !(hero.kind === 'partner' && hero.room.id === room.id))
          .map((room) => {
            const name = isolated(nameOf(room.others[0] ?? { display_name: null }, ''));
            const resting = isResting(room);
            const other = room.others[0];
            const code = room.context.members.find((m) => m.user_id === other?.user_id)?.learning?.code;
            const detail = code ? languageLabel({ code, name: code }, t) : undefined;
            if (group)
              return (
                <Row
                  key={room.id}
                  icon={MessageCircle}
                  avatar={other?.display_name ?? '·'}
                  title={resting ? t('people.home.alsoPartnerBreak', { name }) : name}
                  detail={detail}
                  quiet={resting}
                  onPress={() => router.push(`/room/${room.id}`)}
                  testID={'partner-card-' + room.id}
                />
              );
            return (
              <Row
                key={room.id}
                icon={resting ? Coffee : MessageCircle}
                title={t(resting ? 'people.home.alsoPartnerBreak' : 'people.home.alsoPartner', { name })}
                quiet={resting}
                onPress={() => router.push(`/room/${room.id}`)}
                testID={resting ? `home-partner-row-break-${room.id}` : 'home-partner-row'}
              />
            );
          })}
        {circles.length > 1 ? (
          circles.map((room) => (
            <Row
              key={room.id}
              icon={MessageCircle}
              title={circleTitle(room, t)}
              onPress={() => router.push(`/room/${room.id}`)}
              testID={'circle-card-' + room.id}
            />
          ))
        ) : circleRoom && hero.kind !== 'circle' ? (
          <Row
            icon={MessageCircle}
            title={t('people.home.alsoCircle', { count: circleRoom.member_count })}
            onPress={() => router.push(`/room/${circleRoom.id}`)}
            testID="home-circle-row"
          />
        ) : null}
        <CircleAction matching={matching.data} rooms={rooms.data} />
        {formats
          .filter((state) => state.chosen && !(hero.kind === 'looking' && hero.state.format === state.format))
          .map((state) => (
            <FormatRow key={state.format} state={state} hero={hero} />
          ))}
        <Row
          icon={MessageCircle}
          title={t('people.home.hello')}
          detail={hello.data?.text ? isolated(hello.data.text) : t('people.home.helloEmpty')}
          onPress={() => router.push('/hello')}
          testID="home-hello"
        />
        {membership ? (
          <Row
            icon={GraduationCap}
            title={t('home.campus.member', { university: membership.university.short_name })}
            detail={t('home.campus.memberDetail')}
            onPress={() => router.push('/profile')}
            testID="home-campus"
          />
        ) : null}
        {matching.data &&
        partnerState?.state === 'matched' &&
        !partnerState.room_for_another &&
        !partnerState.at_cap ? (
          <Text variant="note" tone="muted" testID="home-limit">
            {t('people.finding.partnerBreakLimit', { count: matching.data.partner_limit })}
          </Text>
        ) : null}
        {partnerState?.at_cap ? (
          <Text variant="note" tone="muted" testID="home-at-cap">
            {t('people.home.atCap')}
          </Text>
        ) : null}
        {paused ? (
          <Text variant="note" tone="muted" testID="home-paused">
            {t('home.introductions.paused')}
          </Text>
        ) : null}
        {devToolsEnabled() ? (
          <Button
            label={t('safety.demo.title')}
            variant="ghost"
            onPress={() => router.push('/safety-demo')}
            testID="open-safety-demo"
          />
        ) : null}
      </View>
      <View style={{ height: navSpace }} />
    </Screen>
  );
}

/** A partnership on a break, by either person (CIR-10). */
function isResting(room: RoomListItem): boolean {
  return room.on_break || room.partner_on_break;
}

function pickHero(
  matching: { available: boolean; formats: FormatState[] } | undefined,
  partners: RoomListItem[],
  circle: RoomListItem | undefined,
  ready: boolean,
): Hero {
  const formats = matching?.formats ?? [];
  const offered = formats.find((state) => state.introduction !== null);
  if (offered) return { kind: 'introduction', state: offered };
  const active = partners.find((room) => !isResting(room));
  if (active) return { kind: 'partner', room: active };
  if (circle) return { kind: 'circle', room: circle };
  const waiting = formats.find((state) => state.state === 'waiting');
  if (ready && waiting) return { kind: 'looking', state: waiting };
  if (partners[0]) return { kind: 'partner', room: partners[0] }; // on a break: shown calmly, room open
  if (!ready) return { kind: 'notReady' };
  const paused = formats.find((state) => state.state === 'paused');
  if (paused) return { kind: 'paused', state: paused };
  if (matching && !matching.available) return { kind: 'unavailable' };
  return { kind: 'meet' };
}

function HeroCard({ hero, myName }: { hero: Hero; myName: string }) {
  const { t } = useTranslation();
  const router = useRouter();
  const onboarding = useOnboarding();
  const active = onboarding.data?.languages.targets.find((entry) => entry.active)?.language;
  const language = active ? languageLabel(active, t) : '';
  let art: ReactNode = (
    <WaitingRings size={200} active={hero.kind === 'looking'}>
      <PersonBubble name={myName || '·'} tone="you" size={88} decorative />
    </WaitingRings>
  );
  let title = t('people.home.hero.meetTitle');
  let body = t('people.home.hero.meetBody');
  let action: { label: string; onPress: () => void } | null = {
    label: t('people.home.hero.meetOpen'),
    onPress: () => router.push('/finding'),
  };
  switch (hero.kind) {
    case 'introduction': {
      const intro = hero.state.introduction;
      const circle = hero.state.format === 'circle';
      const mine = intro?.my_response === 'accepted';
      title = mine
        ? t('people.home.hero.waitingForThemTitle')
        : circle
          ? t('people.home.hero.circleInviteTitle')
          : t('people.home.hero.introductionTitle');
      body = mine
        ? t('people.home.hero.waitingForThemBody')
        : circle
          ? t('people.home.hero.circleInviteBody', { language: isolated(language) })
          : t('people.home.hero.introductionBody');
      action = intro
        ? {
            label: t('people.home.hero.introductionOpen'),
            onPress: () => router.push(`/introduction/${intro.id}`),
          }
        : null;
      break;
    }
    case 'partner': {
      const them = hero.room.others[0];
      const theirName = them ? nameOf(them, ' ') : ' ';
      art = (
        <PairHero
          me={{ name: myName || '·', tone: 'you' }}
          them={{ name: theirName, tone: 'partner', test: them?.test }}
          size={96}
          entrance="none"
        />
      );
      title = t('people.home.hero.partnerTitle', { name: isolated(theirName) });
      body = hero.room.on_break
        ? t('people.home.hero.myBreakBody')
        : hero.room.partner_on_break
          ? t('people.home.hero.theirBreakBody', { name: isolated(theirName) })
          : t('people.home.hero.partnerBody');
      action = {
        label: t('people.home.hero.partnerOpen'),
        onPress: () => router.push(`/room/${hero.room.id}`),
      };
      break;
    }
    case 'circle':
      art = (
        <CircleSeats
          seats={[
            { name: myName || '·', tone: 'you' },
            ...hero.room.others.map((person, index) => ({
              name: nameOf(person, ' '),
              tone: seatTone(index + 1, true),
              test: person.test,
            })),
          ]}
          capacity={5}
          size={64}
          accessibilityLabel={t('people.circle.label', { count: hero.room.member_count })}
        />
      );
      title = t('people.home.hero.circleTitle');
      body = t('people.home.hero.circleBody', { count: hero.room.member_count });
      action = {
        label: t('people.home.hero.circleOpen'),
        onPress: () => router.push(`/room/${hero.room.id}`),
      };
      break;
    case 'looking':
      title = t('people.home.hero.lookingTitle');
      body = t('people.home.hero.lookingBody');
      action = {
        label: t('people.home.hero.lookingOpen'),
        onPress: () => router.push(`/finding?format=${hero.state.format}`),
      };
      break;
    case 'paused':
      title = t('people.home.hero.pausedTitle');
      body = t('people.home.hero.pausedBody');
      action = {
        label: t('people.finding.resume'),
        onPress: () => router.push(`/finding?format=${hero.state.format}`),
      };
      break;
    case 'notReady':
      title = t('people.home.hero.notReadyTitle');
      body = t('people.home.hero.notReadyBody');
      action = { label: t('people.home.hero.notReadyOpen'), onPress: () => router.push('/questions') };
      break;
    case 'unavailable':
      title = t('people.home.hero.unavailableTitle');
      body = t('people.home.hero.unavailableBody');
      action = null;
      break;
    case 'meet':
      break;
  }
  return (
    <View style={styles.hero} testID={`home-hero-${hero.kind}`}>
      <View style={styles.art}>{art}</View>
      <Text variant="headline" align="center" accessibilityRole="header">
        {title}
      </Text>
      <Text tone="muted" align="center">
        {body}
      </Text>
      {action ? (
        <Button
          label={action.label}
          variant="you"
          size="lg"
          onPress={action.onPress}
          fullWidth
          testID="home-hero-action"
        />
      ) : null}
    </View>
  );
}

function FormatRow({ state, hero }: { state: FormatState; hero: Hero }) {
  const { t } = useTranslation();
  const router = useRouter();
  if (hero.kind === 'introduction' && hero.state.format === state.format) return null;
  if (state.introduction || (hero.kind === 'meet' && state.format === 'partner')) return null;
  const circle = state.format === 'circle';
  if (state.state === 'matched') {
    // A partner on a break leaves a place: "Meet someone new" (CIR-10). Otherwise nothing to search for.
    if (circle || !state.room_for_another) return null;
    return (
      <Row
        icon={MessageCircle}
        title={t('people.home.meetNewPartner')}
        onPress={() => router.push('/finding?format=partner')}
        testID="home-format-partner"
      />
    );
  }
  const title =
    state.state === 'waiting'
      ? circle
        ? t('people.home.alsoLooking')
        : t('people.home.alsoLookingPartner')
      : circle
        ? t('people.home.meetCircle')
        : t('people.home.meetPartner');
  return (
    <Row
      icon={MessageCircle}
      title={title}
      onPress={() => router.push(`/finding?format=${state.format}`)}
      testID={`home-format-${state.format}`}
    />
  );
}

function Row({
  avatar,
  icon: Icon,
  title,
  detail,
  quiet = false,
  onPress,
  testID,
}: {
  avatar?: string;
  icon: IconComponent;
  title: string;
  detail?: string;
  /** Quieter: a partnership on a break. */
  quiet?: boolean;
  onPress: () => void;
  testID: string;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={detail ? `${title}, ${detail}` : title}
      onPress={onPress}
      testID={testID}
      style={({ pressed }) => [styles.row, avatar ? styles.compact : null, pressed && styles.pressed]}>
      {avatar ? (
        <PersonBubble name={avatar} tone={quiet ? 'you' : 'partner'} decorative size={size.touchTarget} />
      ) : (
        <Icon color={color.textMuted} size={size.icon} />
      )}
      <View style={styles.flex}>
        <Text variant={quiet ? 'body' : 'bodyStrong'} tone={quiet ? 'muted' : 'default'}>
          {title}
        </Text>
        {detail ? (
          <Text variant="note" tone="muted" numberOfLines={1}>
            {detail}
          </Text>
        ) : null}
      </View>
      <View style={mirrorStyle()}>
        <ChevronRight color={color.textMuted} size={size.icon} />
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  top: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  hero: {
    alignItems: 'center',
    gap: space.sm,
    padding: space.lg,
    paddingTop: space.xl,
    borderRadius: radius.lg,
    backgroundColor: color.surface,
    shadowColor: elevation.card.shadowColor,
    shadowOpacity: elevation.card.shadowOpacity,
    shadowRadius: elevation.card.shadowRadius,
    shadowOffset: { width: 0, height: elevation.card.shadowOffsetY },
    elevation: elevation.card.elevation,
  },
  art: { minHeight: 200, alignItems: 'center', justifyContent: 'center', marginBottom: space.sm },
  quiet: { gap: space.xs, marginTop: space.md },
  compact: { backgroundColor: color.surface, borderRadius: radius.md, paddingHorizontal: space.md },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    minHeight: size.touchTarget + space.sm,
    paddingVertical: space.sm,
  },
  pressed: { opacity: 0.85 },
  flex: { flex: 1 },
});
