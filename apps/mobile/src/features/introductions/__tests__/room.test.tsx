import { session } from '@/test-support/auth';
import { mockParams, mockRouter } from '@/test-support/router';

import { ApiError } from '@heloyu/api-client';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react-native';
import type { ReactElement } from 'react';

import { resetSessionForTests, startSession } from '@/features/auth/session';
import { api } from '@/lib/api';
import { member, person, room, roomItem } from '@/test-support/people';
import { queryWrapper } from '@/test-support/query';
import { switchToArabic } from '@/test-support/rtl';

import { ExploreScreen, HelloScreen, RoomScreen, TalkScreen } from '..';

jest.mock('@/lib/api', () => ({
  api: {
    room: jest.fn(),
    rooms: jest.fn(),
    roomPhoto: jest.fn(),
    muteRoom: jest.fn(),
    leaveRoom: jest.fn(),
    setClose: jest.fn(),
    matching: jest.fn(),
    hello: jest.fn(),
    saveHello: jest.fn(),
    myProfile: jest.fn(),
    block: jest.fn(),
    report: jest.fn(),
  },
}));
const mocked = jest.mocked(api);
const show = (ui: ReactElement) => render(ui, { wrapper: queryWrapper });

const CIRCLE = room({
  id: 'room-c',
  kind: 'circle',
  member_count: 3,
  capacity: 5,
  members: [
    member({ me: true, person: person({ user_id: 'me', display_name: 'Lina', hello: null }) }),
    member({ person: person({ user_id: 'k', display_name: 'كريم', hello: 'مرحبًا بالجميع' }) }),
    member({ person: person({ user_id: 'i', display_name: 'Inès', hello: null, test: true }) }),
  ],
});

beforeEach(async () => {
  resetSessionForTests();
  for (const fn of Object.values(mocked)) fn.mockReset();
  await startSession(session());
  mocked.room.mockResolvedValue(room());
  mocked.rooms.mockResolvedValue([]);
  mocked.matching.mockResolvedValue({
    circle_limit: 2,
    partner_limit: 1,
    partner_cap: 3,
    available: true,
    ready: true,
    formats: [],
  });
  mocked.myProfile.mockResolvedValue({ display_name: 'Lina' } as never);
  mockParams.current = { id: 'room-1' };
});

describe('a room', () => {
  test('partner: "You and Maya", their hello, the opening question, and an honest next line', async () => {
    mocked.room.mockResolvedValue(
      room({
        members: [
          member({ me: true, person: person({ user_id: 'me', display_name: 'Lina', hello: null }) }),
          member({
            learning: { code: 'ar', level: 'b1' },
            time_zone: 'Asia/Amman',
            person: person({
              lines: [
                { field: 'home_region', value: 'Amman' },
                { field: 'reason', value: 'Family' },
              ],
            }),
          }),
        ],
      }),
    );
    await show(<RoomScreen />);
    expect(await screen.findByTestId('room-title')).toHaveTextContent('You and \u2068Maya\u2069');
    expect(mocked.room).toHaveBeenCalledWith('room-1', 'en');
    const maya = within(screen.getByTestId('room-member-maya'));
    expect(maya.getByText(/I love questions that have no answer/)).toBeOnTheScreen();
    expect(maya.getByText(/Learning Arabic · B1/)).toBeOnTheScreen();
    expect(screen.getByTestId('room-pair-them-outline')).toBeOnTheScreen();
    expect(maya.getByTestId('room-member-time')).toHaveTextContent(/Their time:/);
    expect(screen.queryByTestId('room-line-home_region')).toBeNull();
    await fireEvent.press(screen.getByTestId('room-member-maya'));
    const details = within(await screen.findByTestId('room-person'));
    expect(details.getByTestId('room-line-home_region')).toHaveTextContent(/Amman/);
    expect(details.getByTestId('room-line-reason')).toHaveTextContent(/Why Arabic/i);
    expect(screen.getByTestId('room-opening-question')).toHaveTextContent(/love the sound of/);
    expect(screen.getByTestId('room-next')).toHaveTextContent('Messages come next. Your room will be here.');
    // Nothing that isn't built: no composer, no unread count, no "talk now".
    expect(screen.queryByPlaceholderText(/message/i)).toBeNull();
    expect(screen.queryByText(/unread|Talk now/i)).toBeNull();
  });

  test('a circle lists its people (a test person labelled), without local time unless both chose it', async () => {
    mocked.room.mockResolvedValue(CIRCLE);
    await show(<RoomScreen />);
    expect(await screen.findByTestId('room-title')).toHaveTextContent('Your circle');
    expect(screen.getByText('3 people')).toBeOnTheScreen();
    expect(screen.getByTestId('room-member-k')).toHaveTextContent(/مرحبًا بالجميع/);
    expect(screen.queryByText('No hello yet.')).toBeNull();
    await fireEvent.press(screen.getByTestId('room-member-i'));
    expect(await screen.findByTestId('room-close-i')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('room-person-close'));
    expect(screen.getByLabelText(/Inès.*a test person/)).toBeOnTheScreen();
    expect(screen.queryByTestId('room-member-time')).toBeNull();
  });

  test('Close: one switch per person, saying what it lets them see', async () => {
    mocked.setClose.mockResolvedValue(undefined);
    await show(<RoomScreen />);
    await screen.findByTestId('room-member-maya');
    expect(screen.queryByRole('switch')).toBeNull();
    await fireEvent.press(screen.getByTestId('room-member-maya'));
    const toggle = await screen.findByRole('switch', { name: 'Let \u2068Maya\u2069 see your Close lines' });
    await fireEvent(toggle, 'valueChange', true);
    await waitFor(() => expect(mocked.setClose).toHaveBeenCalledWith('room-1', 'maya', true));
  });

  test('gone (404): said plainly, with a way home; other errors offer a retry', async () => {
    mocked.room.mockRejectedValue(new ApiError(404, 'not_found', 'x'));
    const view = await show(<RoomScreen />);
    expect(await screen.findByTestId('room-gone')).toHaveTextContent(/This room isn’t available/);
    await fireEvent.press(screen.getByTestId('room-back-home'));
    expect(mockRouter.replace).toHaveBeenCalledWith('/home');
    await view.unmount();
    mocked.room.mockRejectedValueOnce(new Error('down'));
    mocked.room.mockResolvedValueOnce(room());
    await show(<RoomScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Try again' }));
    expect(await screen.findByTestId('room-title')).toBeOnTheScreen();
  });

  test('Arabic: the room is asked for in Arabic, title isolated, plural in Arabic', async () => {
    await switchToArabic();
    mocked.room.mockResolvedValue(CIRCLE);
    await show(<RoomScreen />);
    expect(await screen.findByTestId('room-title')).toHaveTextContent('حلقتك');
    expect(mocked.room).toHaveBeenCalledWith('room-1', 'ar');
    expect(screen.getByText('3 أشخاص')).toBeOnTheScreen();
  });
});

describe('your call', () => {
  const openYourCall = async () => {
    await fireEvent.press(await screen.findByRole('button', { name: 'Your call' }));
    return within(screen.getByTestId('your-call'));
  };

  test('four tiles, each saying what it does; Mute is private and immediate', async () => {
    mocked.muteRoom.mockResolvedValue(undefined);
    await show(<RoomScreen />);
    const sheet = await openYourCall();
    expect(sheet.getByRole('button', { name: /^Mute\. Nobody is told/ })).toBeOnTheScreen();
    expect(
      sheet.getByRole('button', { name: /^Leave\. Your partnership ends for both of you/ }),
    ).toBeOnTheScreen();
    expect(sheet.getByRole('button', { name: /^Report\./ })).toBeOnTheScreen();
    expect(sheet.getByRole('button', { name: /^Block\./ })).toBeOnTheScreen();
    mocked.room.mockResolvedValue(room({ muted: true }));
    await fireEvent.press(sheet.getByTestId('your-call-mute'));
    await waitFor(() => expect(mocked.muteRoom).toHaveBeenCalledWith('room-1', true));
    expect(await screen.findByTestId('room-muted')).toHaveTextContent('Muted. Only you know.');
    expect(screen.getByTestId('your-call-unmute')).toBeOnTheScreen();
    // The sheet's own close button (the device test closes it this way) leaves the room's note.
    await fireEvent.press(screen.getByTestId('your-call-close'));
    await waitFor(() => expect(screen.queryByTestId('your-call-unmute')).toBeNull());
    expect(screen.getByTestId('room-muted')).toBeOnTheScreen();
  });

  test('Leave asks once, then the room is gone', async () => {
    mocked.leaveRoom.mockResolvedValue(undefined);
    await show(<RoomScreen />);
    const sheet = await openYourCall();
    await fireEvent.press(sheet.getByTestId('your-call-leave'));
    const dialog = within(await screen.findByTestId('leave-dialog'));
    expect(dialog.getByText(/the room closes for both of you/)).toBeOnTheScreen();
    await fireEvent.press(dialog.getByRole('button', { name: 'Leave' }));
    await waitFor(() => expect(mocked.leaveRoom).toHaveBeenCalledWith('room-1'));
    expect(mockRouter.replace).toHaveBeenCalledWith('/home');
  });

  test('Stay keeps you in; a failed leave is said and nothing changes', async () => {
    mocked.leaveRoom.mockRejectedValue(new ApiError(500, 'server_error', 'x'));
    await show(<RoomScreen />);
    let sheet = await openYourCall();
    await fireEvent.press(sheet.getByTestId('your-call-leave'));
    await fireEvent.press(
      within(await screen.findByTestId('leave-dialog')).getByRole('button', { name: 'Stay' }),
    );
    expect(mocked.leaveRoom).not.toHaveBeenCalled();
    sheet = within(await screen.findByTestId('your-call'));
    await fireEvent.press(sheet.getByTestId('your-call-leave'));
    await fireEvent.press(
      within(await screen.findByTestId('leave-dialog')).getByRole('button', { name: 'Leave' }),
    );
    expect(await screen.findByTestId('your-call-error')).toHaveTextContent('That didn’t work. Try again.');
    expect(mockRouter.replace).not.toHaveBeenCalled();
  });

  test('in a circle, Report asks who it is about, and the report says it came from this room', async () => {
    mocked.room.mockResolvedValue(CIRCLE);
    mocked.report.mockResolvedValue({
      id: 'r1',
      category: 'spam',
      status: 'received',
      created_at: '2026-12-23T09:00:00Z',
    });
    await show(<RoomScreen />);
    const sheet = await openYourCall();
    expect(sheet.getByRole('button', { name: /^Leave\. You leave this circle at once/ })).toBeOnTheScreen();
    await fireEvent.press(sheet.getByTestId('your-call-report'));
    await fireEvent.press(await screen.findByTestId('your-call-person-k'));
    await fireEvent.press(await screen.findByRole('radio', { name: 'Spam or advertising' }));
    await fireEvent.press(screen.getByRole('checkbox', { name: /Also block/ }));
    await fireEvent.press(screen.getByTestId('report-send'));
    await screen.findByTestId('report-sent');
    expect(mocked.report).toHaveBeenCalledWith({
      context: 'room',
      room_id: 'room-c',
      user_id: 'k',
      category: 'spam',
      also_block: false,
    });
  });

  test('Block in a partner room goes straight to that person, then home', async () => {
    mocked.block.mockResolvedValue(undefined);
    await show(<RoomScreen />);
    const sheet = await openYourCall();
    await fireEvent.press(sheet.getByTestId('your-call-block'));
    expect(await screen.findByRole('radio', { name: 'Block Maya' })).toBeChecked();
    await fireEvent.press(screen.getByTestId('person-confirm'));
    await waitFor(() => expect(mocked.block).toHaveBeenCalledWith('maya'));
    await waitFor(() => expect(mockRouter.replace).toHaveBeenCalledWith('/home'));
  });
});

describe('talk and explore', () => {
  test('Talk lists your real rooms as big rows; muted ones say so', async () => {
    mocked.rooms.mockResolvedValue([
      roomItem(),
      roomItem({
        id: 'room-c',
        kind: 'circle',
        member_count: 3,
        muted: true,
        others: [
          person({ user_id: 'k', display_name: 'كريم' }),
          person({ user_id: 'i', display_name: 'Inès', test: true }),
        ],
      }),
    ]);
    await show(<TalkScreen />);
    expect(await screen.findByRole('button', { name: '\u2068Maya\u2069, Partner' })).toBeOnTheScreen();
    const circle = screen.getByTestId('talk-room-room-c');
    expect(circle.props.accessibilityLabel).toBe(
      'Circle, \u2068كريم\u2069, \u2068Inès\u2069, a test person, Muted',
    );
    await fireEvent.press(circle);
    expect(mockRouter.push).toHaveBeenCalledWith('/room/room-c');
  });

  test('Talk with no rooms is quiet and honest, with one way to start', async () => {
    await show(<TalkScreen />);
    expect(await screen.findByTestId('talk-empty')).toHaveTextContent(/after your first hello/);
    await fireEvent.press(screen.getByRole('button', { name: 'Meet someone' }));
    expect(mockRouter.push).toHaveBeenCalledWith('/finding');
  });

  test('Talk failing to load offers a retry', async () => {
    mocked.rooms.mockRejectedValueOnce(new Error('down'));
    await show(<TalkScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Try again' }));
    expect(await screen.findByTestId('talk-empty')).toBeOnTheScreen();
  });

  test('Explore says honestly what is coming, with no fake cards', async () => {
    await show(<ExploreScreen />);
    expect(screen.getByRole('header', { name: 'Explore' })).toBeOnTheScreen();
    expect(screen.getByText('Stories, words and reading are on their way.')).toBeOnTheScreen();
    expect(screen.queryAllByRole('button')).toHaveLength(0);
  });

  test('Arabic: Talk and Explore are translated', async () => {
    await switchToArabic();
    await show(<ExploreScreen />);
    expect(screen.getByRole('header', { name: 'استكشاف' })).toBeOnTheScreen();
  });
});

describe('your hello', () => {
  test('the live preview shows what others will see; saving trims it', async () => {
    mocked.hello.mockResolvedValue({ text: null });
    mocked.saveHello.mockResolvedValue({ text: 'Hola, I bake bread' });
    await show(<HelloScreen />);
    await fireEvent.changeText(await screen.findByTestId('hello-input'), '  Hola, I bake bread  ');
    expect(screen.getByTestId('hello-bubble')).toHaveTextContent(/Hola, I bake bread/);
    await fireEvent.press(screen.getByTestId('hello-save'));
    await waitFor(() => expect(mocked.saveHello).toHaveBeenCalledWith('Hola, I bake bread'));
    expect(await screen.findByRole('button', { name: 'Saved' })).toBeOnTheScreen();
  });

  test('the saved hello is shown, and can be removed', async () => {
    mocked.hello.mockResolvedValue({ text: 'Bonjour' });
    mocked.saveHello.mockResolvedValue({ text: null });
    await show(<HelloScreen />);
    expect(await screen.findByDisplayValue('Bonjour')).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'Remove it' }));
    await waitFor(() => expect(mocked.saveHello).toHaveBeenCalledWith(null));
  });

  test('the counter appears only near the limit, and past it saving is off', async () => {
    mocked.hello.mockResolvedValue({ text: null });
    await show(<HelloScreen />);
    const input = await screen.findByTestId('hello-input');
    await fireEvent.changeText(input, 'a'.repeat(100));
    expect(screen.queryByTestId('hello-counter')).toBeNull();
    await fireEvent.changeText(input, 'a'.repeat(130));
    expect(screen.getByTestId('hello-counter')).toHaveTextContent('10 left');
    await fireEvent.changeText(input, 'a'.repeat(141));
    expect(screen.getByTestId('hello-counter')).toHaveTextContent('Keep it under 140 characters.');
    expect(screen.getByTestId('hello-save')).toBeDisabled();
  });

  test('contact details are refused kindly; other failures are said', async () => {
    mocked.hello.mockResolvedValue({ text: null });
    mocked.saveHello.mockRejectedValueOnce(
      new ApiError(422, 'validation_error', 'x', { fields: { text: ['contact_details'] } }),
    );
    await show(<HelloScreen />);
    await fireEvent.changeText(await screen.findByTestId('hello-input'), 'call me on 0851234567');
    await fireEvent.press(screen.getByTestId('hello-save'));
    expect(await screen.findByTestId('hello-problem')).toHaveTextContent(/Keep contact details for later/);
    mocked.saveHello.mockRejectedValueOnce(new Error('down'));
    await fireEvent.press(screen.getByTestId('hello-save'));
    expect(await screen.findByTestId('hello-error')).toHaveTextContent('That didn’t work. Try again.');
  });

  test('Arabic: counted by characters, not bytes', async () => {
    await switchToArabic();
    mocked.hello.mockResolvedValue({ text: null });
    await show(<HelloScreen />);
    await fireEvent.changeText(await screen.findByTestId('hello-input'), 'م'.repeat(135));
    expect(screen.getByTestId('hello-counter')).toHaveTextContent('بقي 5');
  });
});

test('room cards open only the approved sections in a person sheet', async () => {
  mocked.room.mockResolvedValue(
    room({
      members: [
        member({ me: true, person: person({ user_id: 'me' }) }),
        member({
          person: person({
            approved_page: {
              headline: 'Mountain walks',
              about: 'I explore on foot',
              topics: 'Nature\nHiking\nTravel',
              ask: 'Where?\nWhen?\nHow?',
            },
          }),
        }),
      ],
    }),
  );
  await show(<RoomScreen />);
  const card = await screen.findByTestId('room-member-maya');
  expect(card.props.accessibilityRole).toBe('button');
  expect(card.props.accessibilityLabel).toMatch(/Maya/);
  expect(screen.queryByText('Mountain walks')).toBeNull();
  await fireEvent.press(card);
  expect(await screen.findByText('Mountain walks')).toBeOnTheScreen();
  expect(screen.getAllByTestId('page-topic')).toHaveLength(3);
  expect(screen.getAllByTestId('page-question')).toHaveLength(3);
  expect(screen.getByTestId('room-close-maya')).toBeOnTheScreen();
});

test('Talk allows a bilingual exchange title to wrap', async () => {
  const item = roomItem({ kind: 'circle', member_count: 3 });
  mocked.rooms.mockResolvedValue([
    {
      ...item,
      context: {
        ...item.context,
        kind: 'circle',
        circle_kind: 'exchange',
        language_code: 'ar',
        second_language_code: 'en',
      },
    },
  ]);
  await show(<TalkScreen />);
  expect(
    (await screen.findByText('Arabic and English exchange · 3 people')).props.numberOfLines,
  ).toBeUndefined();
});
