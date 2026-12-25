import type { Campus, Matching, MyProfile, Onboarding, Settings } from '@heloyu/api-client';
import { onlineManager, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useEffect, useState, type ComponentType } from 'react';
import { StyleSheet, View } from 'react-native';

import { HomeScreen } from '@/features/home';
import {
  ExploreScreen,
  FindingScreen,
  HelloScreen,
  IntroductionScreen,
  RoomScreen,
  TalkScreen,
} from '@/features/introductions';
import { FloatingNavBar, type NavPlace } from '@/ui';

import { introduction, matching, member, person, room, roomContext, roomItem } from './people-fixtures';

/**
 * The dev state gallery (brief 5.7): every Phase 4 screen in each of its states, with fictional people only,
 * for the visual review and screenshots. Each state renders the real screen over a query client seeded with
 * its data, so nothing is fetched for it (never shipped: src/dev is empty in production bundles).
 */
type Seed = (key: readonly unknown[], data: unknown) => void;

export type PeopleState = {
  key: string;
  title: string;
  screen: ComponentType;
  place?: NavPlace;
  seed: (set: Seed) => void;
};

const LINA: MyProfile = {
  display_name: 'Lina',
  active_language: null,
  photo_visibility: 'hidden',
  photo: null,
  lines: [],
} as unknown as MyProfile;
const ARABIC = {
  code: 'ar',
  name: 'Arabic',
  native_name: 'عربي',
  script: 'Arab',
  direction: 'rtl' as const,
  parent_code: null,
  matching_status: 'open' as const,
  ui_localized: true,
  ai_supported: true,
  level_scale: 'cefr',
};
const ONBOARDING = {
  step: 'done',
  languages: {
    targets: [{ language: ARABIC, level: 'b1', active: true }],
    spoken: [{ ...ARABIC, code: 'en', name: 'English', native_name: 'English', direction: 'ltr' }],
  },
  profile: { gender: null, home_country: null },
  preferences: {
    interests: ['food'],
    modes: ['text'],
    formats: ['partner', 'circle'],
    usually_free: ['evenings'],
    comfortable_with: 'anyone',
    scope: 'world',
    timezone: 'Europe/Dublin',
    frequency: 'weekly',
  },
  spark: false,
} as unknown as Onboarding;
const LONG = 'Maximiliana-Alexandrina Montgomery';
const KARIM = person({ user_id: 'karim', display_name: 'كريم', hello: 'أحبّ الطبخ والقصص القصيرة' });
const INES = person({ user_id: 'ines', display_name: 'Inès', hello: null, test: true });
const SALMA = person({ user_id: 'salma', display_name: 'سلمى', hello: 'Bonjour à tous' });
const offered = (format: 'partner' | 'circle', id = 'intro-1') => ({
  id,
  format,
  expires_at: introduction().expires_at,
  my_response: 'pending' as const,
});

function base(set: Seed, overrides: { matching?: Matching } = {}) {
  set(['my-profile'], LINA);
  set(['onboarding'], ONBOARDING);
  set(['settings'], { matching_paused: false } as Settings);
  set(['campus'], { membership: null, invite: null } as Campus);
  set(['questions'], { version: 1, questions: [], answers: [], ready_for_matching: true });
  set(['hello'], { text: 'I love questions that have no answer' });
  set(['rooms'], []);
  set(['matching'], overrides.matching ?? matching([{ chosen: true }, { format: 'circle', chosen: true }]));
  set(['interests', 'en'], [{ code: 'food', name: 'Food and cooking' }]);
  set(['interests', 'ar'], [{ code: 'food', name: 'الطعام والطبخ' }]);
}

const intro = (data: ReturnType<typeof introduction>) => (set: Seed) => {
  base(set);
  set(['introduction', ''], data);
};
const inRoom = (data: ReturnType<typeof room>) => (set: Seed) => {
  base(set);
  set(['room', '', 'en'], data);
  set(['room', '', 'ar'], data);
};
const PARTNER_ROOM = room({
  members: [
    member({ me: true, person: person({ user_id: 'me', display_name: 'Lina', hello: null }) }),
    member({
      learning: { code: 'ar', level: 'b1' },
      time_zone: 'Asia/Amman',
      person: person({ lines: [{ field: 'home_region', value: 'Amman, Jordan' }] }),
    }),
  ],
});
const CIRCLE_ROOM = room({
  id: 'room-c',
  kind: 'circle',
  member_count: 4,
  capacity: 5,
  members: [
    member({ me: true, person: person({ user_id: 'me', display_name: 'Lina', hello: null }) }),
    member({ person: KARIM, learning: { code: 'ar', level: 'a2' } }),
    member({ person: INES }),
    member({ person: SALMA, close: true }),
  ],
});

export const PEOPLE_STATES: PeopleState[] = [
  ...[0, 1, 2].flatMap((count) =>
    [HomeScreen, TalkScreen].map((screen): PeopleState => ({
      key: (screen === HomeScreen ? 'home' : 'talk') + '-combined-' + count,
      title: 'Full partner list and ' + count + ' circles',
      screen,
      place: screen === HomeScreen ? 'people' : 'talk',
      seed: (set) => {
        const partners = [
          KARIM,
          INES,
          SALMA,
          person({ user_id: 'long', display_name: LONG }),
          person({ user_id: 'last', display_name: 'Omar' }),
        ];
        const limit = 2;
        base(set, {
          matching: matching(
            [
              { chosen: true, state: 'matched', room_for_another: false },
              {
                format: 'circle',
                chosen: true,
                state: count ? 'matched' : 'idle',
                room_for_another: count < limit,
                at_cap: count === limit,
              },
            ],
            { partner_limit: partners.length, circle_limit: limit },
          ),
        });
        set(
          ['rooms'],
          [
            ...partners.map((other, i) => roomItem({ id: 'partner' + i, others: [other] })),
            ...Array.from({ length: count }, (_, i) =>
              roomItem({
                id: 'circle' + i,
                kind: 'circle',
                member_count: 3,
                others: [KARIM, INES],
                context: roomContext({
                  kind: 'circle',
                  circle_kind: i ? 'exchange' : 'same_language',
                  second_language_code: i ? 'en' : null,
                }),
              }),
            ),
          ],
        );
      },
    })),
  ),
  ...[2, 5].map((count): PeopleState => ({
    key: 'home-partners-' + count,
    title: 'People: ' + count + ' partners',
    screen: HomeScreen,
    place: 'people',
    seed: (set) => {
      const people = [
        KARIM,
        INES,
        SALMA,
        person({ user_id: 'long', display_name: LONG }),
        person({ user_id: 'last', display_name: 'Omar' }),
      ];
      base(set, {
        matching: matching([{ chosen: true, state: 'matched', room_for_another: count < people.length }], {
          circle_limit: 2,
          partner_limit: people.length,
          partner_cap: people.length + 2,
        }),
      });
      set(
        ['rooms'],
        people.slice(0, count).map((other, index) => roomItem({ id: 'partner' + index, others: [other] })),
      );
    },
  })),
  {
    key: 'home-meet',
    title: 'People: meet someone',
    screen: HomeScreen,
    place: 'people',
    seed: (set) => base(set),
  },
  {
    key: 'home-introduction',
    title: 'People: an introduction is waiting',
    screen: HomeScreen,
    place: 'people',
    seed: (set) =>
      base(set, {
        matching: matching([{ chosen: true, state: 'matched', introduction: offered('partner') }]),
      }),
  },
  {
    key: 'home-partner',
    title: 'People: your partner',
    screen: HomeScreen,
    place: 'people',
    seed: (set) => {
      base(set);
      set(
        ['rooms'],
        [roomItem(), roomItem({ id: 'room-c', kind: 'circle', member_count: 3, others: [KARIM, INES] })],
      );
    },
  },
  {
    key: 'home-circle',
    title: 'People: your circle',
    screen: HomeScreen,
    place: 'people',
    seed: (set) => {
      base(set);
      set(
        ['rooms'],
        [roomItem({ id: 'room-c', kind: 'circle', member_count: 4, others: [KARIM, INES, SALMA] })],
      );
    },
  },
  {
    key: 'home-looking',
    title: 'People: looking',
    screen: HomeScreen,
    place: 'people',
    seed: (set) => base(set, { matching: matching([{ chosen: true, state: 'waiting' }]) }),
  },
  {
    key: 'home-paused',
    title: 'People: paused',
    screen: HomeScreen,
    place: 'people',
    seed: (set) =>
      base(set, { matching: matching([{ chosen: true, state: 'paused', paused_reason: 'self' }]) }),
  },
  {
    key: 'home-not-ready',
    title: 'People: questions first',
    screen: HomeScreen,
    place: 'people',
    seed: (set) => {
      base(set);
      set(['questions'], { version: 1, questions: [], answers: [], ready_for_matching: false });
    },
  },
  {
    key: 'home-unavailable',
    title: 'People: introductions resting',
    screen: HomeScreen,
    place: 'people',
    seed: (set) => base(set, { matching: matching([], { available: false }) }),
  },
  { key: 'finding-idle', title: 'Finding: ready', screen: FindingScreen, seed: (set) => base(set) },
  {
    key: 'finding-looking',
    title: 'Finding: looking',
    screen: FindingScreen,
    seed: (set) =>
      base(set, {
        matching: matching([
          { chosen: true, state: 'waiting' },
          { format: 'circle', chosen: true },
        ]),
      }),
  },
  {
    key: 'finding-nobody',
    title: 'Finding: nobody fits yet',
    screen: FindingScreen,
    seed: (set) =>
      base(set, {
        matching: matching([
          { chosen: true, state: 'waiting', nobody_fits: true, suggestions: ['widen_scope', 'other_format'] },
        ]),
      }),
  },
  {
    key: 'finding-paused',
    title: 'Finding: paused',
    screen: FindingScreen,
    seed: (set) =>
      base(set, { matching: matching([{ chosen: true, state: 'paused', paused_reason: 'expired_twice' }]) }),
  },
  {
    key: 'intro-partner',
    title: 'Introduction: partner',
    screen: IntroductionScreen,
    seed: intro(
      introduction({
        facts: [
          { kind: 'interest', value: 'food' },
          { kind: 'time', value: 'evenings' },
        ],
      }),
    ),
  },
  {
    key: 'intro-long-name',
    title: 'Introduction: a long name, a test person',
    screen: IntroductionScreen,
    seed: intro(introduction({ people: [person({ display_name: LONG, test: true })] })),
  },
  {
    key: 'intro-waiting',
    title: 'Introduction: you said hello',
    screen: IntroductionScreen,
    seed: intro(introduction({ my_response: 'accepted' })),
  },
  {
    key: 'intro-circle',
    title: 'Introduction: a circle forming',
    screen: IntroductionScreen,
    seed: intro(introduction({ format: 'circle', people: [], said_yes: 1, size: 3 })),
  },
  {
    key: 'intro-seat',
    title: 'Introduction: a seat in a circle',
    screen: IntroductionScreen,
    seed: intro(introduction({ format: 'circle', people: [], seat: true, circle_members: 4, size: 5 })),
  },
  {
    key: 'yes-partner',
    title: "It's a yes: partner",
    screen: IntroductionScreen,
    seed: intro(introduction({ state: 'accepted', my_response: 'accepted', room_id: 'room-1' })),
  },
  {
    key: 'yes-circle',
    title: "It's a yes: circle",
    screen: IntroductionScreen,
    seed: intro(
      introduction({
        format: 'circle',
        state: 'accepted',
        my_response: 'accepted',
        room_id: 'room-c',
        people: [KARIM, INES],
        size: 3,
      }),
    ),
  },
  {
    key: 'intro-expired',
    title: 'Introduction: passed',
    screen: IntroductionScreen,
    seed: intro(introduction({ state: 'expired' })),
  },
  { key: 'room-partner', title: 'Room: partner', screen: RoomScreen, seed: inRoom(PARTNER_ROOM) },
  { key: 'room-circle', title: 'Room: circle', screen: RoomScreen, seed: inRoom(CIRCLE_ROOM) },
  {
    key: 'room-muted',
    title: 'Room: muted',
    screen: RoomScreen,
    seed: inRoom({ ...CIRCLE_ROOM, muted: true }),
  },
  {
    key: 'room-long-name',
    title: 'Room: a long name',
    screen: RoomScreen,
    seed: inRoom(
      room({
        members: [
          member({ me: true, person: person({ user_id: 'me', display_name: 'Lina', hello: null }) }),
          member({ person: person({ display_name: LONG }) }),
        ],
      }),
    ),
  },
  { key: 'talk-empty', title: 'Talk: quiet', screen: TalkScreen, place: 'talk', seed: (set) => base(set) },
  {
    key: 'talk-rooms',
    title: 'Talk: your rooms',
    screen: TalkScreen,
    place: 'talk',
    seed: (set) => {
      base(set);
      set(
        ['rooms'],
        [
          roomItem(),
          roomItem({
            id: 'room-c',
            kind: 'circle',
            member_count: 4,
            muted: true,
            others: [KARIM, INES, SALMA],
          }),
        ],
      );
    },
  },
  // CIR-10: a partner break, on either side, several partners, and the cap.
  {
    key: 'home-my-break',
    title: 'People: you are on a break',
    screen: HomeScreen,
    place: 'people',
    seed: (set) => {
      base(set, { matching: matching([{ chosen: true, state: 'matched' }, { format: 'circle' }]) });
      set(['rooms'], [roomItem({ on_break: true })]);
    },
  },
  {
    key: 'home-their-break',
    title: 'People: your partner is on a break',
    screen: HomeScreen,
    place: 'people',
    seed: (set) => {
      base(set, { matching: matching([{ chosen: true, state: 'matched' }, { format: 'circle' }]) });
      set(['rooms'], [roomItem({ partner_on_break: true })]);
    },
  },
  {
    key: 'home-partners',
    title: 'People: a partner, and one on a break',
    screen: HomeScreen,
    place: 'people',
    seed: (set) => {
      base(set, {
        matching: matching([
          { chosen: true, state: 'matched', room_for_another: false },
          { format: 'circle' },
        ]),
      });
      set(['rooms'], [roomItem({ id: 'room-k', others: [KARIM] }), roomItem({ on_break: true })]);
    },
  },
  {
    key: 'home-at-cap',
    title: 'People: as many partners as allowed',
    screen: HomeScreen,
    place: 'people',
    seed: (set) => {
      base(set, {
        matching: matching([
          { chosen: true, state: 'matched', room_for_another: false, at_cap: true },
          { format: 'circle' },
        ]),
      });
      set(
        ['rooms'],
        [KARIM, INES, SALMA, person(), person({ user_id: 'omar', display_name: 'Omar' })].map((who, index) =>
          roomItem({
            id: `room-${index}`,
            others: [who],
            on_break: index > 0,
            partner_on_break: index === 0,
          }),
        ),
      );
    },
  },
  {
    key: 'finding-at-cap',
    title: 'Finding: as many partners as allowed',
    screen: FindingScreen,
    seed: (set) =>
      base(set, {
        matching: matching([
          { chosen: true, state: 'matched', room_for_another: false, at_cap: true },
          { format: 'circle', chosen: true },
        ]),
      }),
  },
  {
    key: 'room-my-break',
    title: 'Room: you are on a break',
    screen: RoomScreen,
    seed: inRoom({ ...PARTNER_ROOM, on_break: true }),
  },
  {
    key: 'room-their-break',
    title: 'Room: your partner is on a break',
    screen: RoomScreen,
    seed: inRoom({ ...PARTNER_ROOM, partner_on_break: true }),
  },
  {
    key: 'talk-breaks',
    title: 'Talk: partners on a break',
    screen: TalkScreen,
    place: 'talk',
    seed: (set) => {
      base(set);
      set(
        ['rooms'],
        [
          roomItem({ id: 'room-k', others: [KARIM] }),
          roomItem({ on_break: true }),
          roomItem({ id: 'room-s', others: [SALMA], partner_on_break: true }),
        ],
      );
    },
  },
  { key: 'explore', title: 'Explore', screen: ExploreScreen, place: 'explore', seed: (set) => base(set) },
  {
    key: 'hello-empty',
    title: 'Your hello: empty',
    screen: HelloScreen,
    seed: (set) => {
      base(set);
      set(['hello'], { text: null });
    },
  },
  { key: 'hello-filled', title: 'Your hello: saved', screen: HelloScreen, seed: (set) => base(set) },
];

/**
 * One state: the real screen over its own seeded client, under the bar where it has one. React Query is told
 * it is offline while a state is open, so the screens' own polling and every button stay local: nothing reaches
 * the development API (and so no real account's data can appear in a screenshot).
 */
export function PeopleStateView({ state }: { state: PeopleState }) {
  const [client] = useState(() => {
    const seeded = new QueryClient({
      defaultOptions: { queries: { staleTime: Infinity, retry: false, refetchInterval: false } },
    });
    state.seed((key, data) => seeded.setQueryData(key, data));
    return seeded;
  });
  useEffect(() => {
    onlineManager.setOnline(false);
    return () => {
      onlineManager.setOnline(true);
      client.clear(); // a throwaway client: drop its queries and their timers
    };
  }, [client]);
  const Screen = state.screen;
  return (
    <QueryClientProvider client={client}>
      <View style={styles.fill} testID={`people-state-${state.key}`}>
        <Screen />
        {state.place ? <FloatingNavBar current={state.place} onNavigate={() => undefined} /> : null}
      </View>
    </QueryClientProvider>
  );
}

const styles = StyleSheet.create({ fill: { flex: 1 } });
