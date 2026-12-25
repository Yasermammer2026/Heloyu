import type {
  FormatState,
  Introduction,
  Matching,
  Person,
  Room,
  RoomContext,
  RoomListItem,
  RoomMember,
} from '@heloyu/api-client';

/** Fictional people, introductions and rooms: the Phase 4 screen tests and the dev state gallery (never shipped). */
export function person(overrides: Partial<Person> = {}): Person {
  return {
    user_id: 'maya',
    display_name: 'Maya',
    hello: 'I love questions that have no answer',
    photo_shown: false,
    lines: [],
    test: false,
    ...overrides,
  };
}

export function formatState(overrides: Partial<FormatState> = {}): FormatState {
  return {
    format: 'partner',
    chosen: false,
    state: 'idle',
    paused_reason: null,
    waiting_since: null,
    nobody_fits: false,
    suggestions: [],
    introduction: null,
    room: null,
    rooms: [],
    room_for_another: true,
    at_cap: false,
    ...overrides,
  };
}

export function matching(formats: Partial<FormatState>[] = [], overrides: Partial<Matching> = {}): Matching {
  const partner = formats.find((f) => (f.format ?? 'partner') === 'partner');
  const circle = formats.find((f) => f.format === 'circle');
  return {
    circle_limit: 2,
    partner_limit: 1,
    partner_cap: 3,
    available: true,
    ready: true,
    formats: [formatState({ ...partner, format: 'partner' }), formatState({ ...circle, format: 'circle' })],
    ...overrides,
  };
}

/** Just under two days from now, so "about 47 hours left" holds whenever the tests run. */
export const IN_TWO_DAYS = new Date(Date.now() + 47.5 * 3_600_000).toISOString();

export function introduction(overrides: Partial<Introduction> = {}): Introduction {
  return {
    id: 'intro-1',
    format: 'partner',
    state: 'offered',
    my_response: 'pending',
    created_at: '2026-12-23T09:00:00Z',
    expires_at: IN_TWO_DAYS,
    facts: [{ kind: 'each_others_language', value: null }],
    people: [person()],
    room_id: null,
    said_yes: null,
    size: 2,
    seat: false,
    circle_members: null,
    ...overrides,
  };
}

export function roomContext(overrides: Partial<RoomContext> = {}): RoomContext {
  return {
    room_id: 'room-1',
    kind: 'partner',
    language_code: 'ar',
    members: [],
    shared_interests: [],
    facts: [],
    ...overrides,
  };
}

export function roomItem(overrides: Partial<RoomListItem> = {}): RoomListItem {
  return {
    id: 'room-1',
    kind: 'partner',
    member_count: 2,
    others: [person()],
    muted: false,
    on_break: false,
    partner_on_break: false,
    created_at: '2026-12-23T09:00:00Z',
    context: roomContext(),
    ...overrides,
  };
}

export function member(overrides: Partial<RoomMember> = {}): RoomMember {
  return {
    me: false,
    person: person(),
    learning: null,
    close: false,
    time_zone: null,
    on_break: false,
    ...overrides,
  };
}

export function room(overrides: Partial<Room> = {}): Room {
  return {
    id: 'room-1',
    kind: 'partner',
    language: {
      code: 'ar',
      name: 'Arabic',
      native_name: 'عربي',
      script: 'Arab',
      direction: 'rtl',
      parent_code: null,
      matching_status: 'open',
      ui_localized: true,
      ai_supported: true,
      level_scale: 'cefr',
    },
    member_count: 2,
    capacity: 2,
    members: [
      member({ me: true, person: person({ user_id: 'me', display_name: 'Lina', hello: null }) }),
      member(),
    ],
    opening_question: { id: 'q1', text: 'What word in your language do you love the sound of?' },
    muted: false,
    on_break: false,
    partner_on_break: false,
    created_at: '2026-12-23T09:00:00Z',
    joined_at: '2026-12-23T09:00:00Z',
    context: roomContext(),
    ...overrides,
  };
}
