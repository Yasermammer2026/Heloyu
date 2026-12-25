import { ApiError } from '@heloyu/api-client';
import { session } from '@/test-support/auth';
import { mockParams, mockRouter } from '@/test-support/router';

import { fireEvent, render, screen, waitFor, within } from '@testing-library/react-native';
import type { ReactElement } from 'react';

import { resetSessionForTests, startSession } from '@/features/auth/session';
import { api } from '@/lib/api';
import { matching, person, room, roomItem } from '@/test-support/people';
import { queryWrapper } from '@/test-support/query';
import { switchToArabic } from '@/test-support/rtl';

import { FindingScreen, RoomScreen, TalkScreen } from '..';

/** The partner break (CIR-10): Your call, its sheet, the room's calm line, Talk and Finding at the active limit. */
jest.mock('@/lib/api', () => ({
  api: {
    room: jest.fn(),
    rooms: jest.fn(),
    roomPhoto: jest.fn(),
    muteRoom: jest.fn(),
    setBreak: jest.fn(),
    leaveRoom: jest.fn(),
    setClose: jest.fn(),
    matching: jest.fn(),
    changeMatching: jest.fn(),
    onboarding: jest.fn(),
    myProfile: jest.fn(),
    block: jest.fn(),
    report: jest.fn(),
  },
}));
const mocked = jest.mocked(api);
const show = (ui: ReactElement) => render(ui, { wrapper: queryWrapper });
const MAYS_SIDE = matching([{ chosen: true, state: 'matched', room_for_another: true }]);
/** Words that would tell one partner about the other meeting someone (owner's decision: never). */
const ABOUT_THE_OTHER = /(may|might|could|will|has|is) (meet|met|meeting)|only partner|their other/i;

beforeEach(async () => {
  resetSessionForTests();
  for (const fn of Object.values(mocked)) fn.mockReset();
  await startSession(session());
  mocked.room.mockResolvedValue(room());
  mocked.rooms.mockResolvedValue([]);
  mocked.matching.mockResolvedValue(MAYS_SIDE);
  mocked.myProfile.mockResolvedValue({ display_name: 'Lina' } as never);
  mocked.setBreak.mockResolvedValue(undefined);
  mockParams.current = { id: 'room-1' };
  mockRouter.push.mockReset();
});

const openYourCall = async () => {
  await fireEvent.press(await screen.findByRole('button', { name: 'Your call' }));
  return within(screen.getByTestId('your-call'));
};

describe('Your call', () => {
  test('a partner room has "Take a break" between mute and leave; a circle has none', async () => {
    await show(<RoomScreen />);
    const sheet = await openYourCall();
    const order = sheet
      .getAllByRole('button')
      .map((tile) => tile.props.testID as string)
      .filter((id) => id?.startsWith('your-call-') && id !== 'your-call-close');
    expect(order.slice(0, 3)).toEqual(['your-call-mute', 'your-call-take-break', 'your-call-leave']);
    expect(sheet.getByRole('button', { name: /^Take a break\. The room stays/ })).toBeOnTheScreen();
  });

  test('a circle offers no break', async () => {
    mocked.room.mockResolvedValue(room({ id: 'room-c', kind: 'circle', capacity: 5 }));
    await show(<RoomScreen />);
    const sheet = await openYourCall();
    expect(sheet.queryByTestId('your-call-take-break')).toBeNull();
    expect(sheet.queryByTestId('your-call-end-break')).toBeNull();
  });

  test('the sheet says what stays, that the partner sees it, and points to the pause; Cancel changes nothing', async () => {
    await show(<RoomScreen />);
    const sheet = await openYourCall();
    await fireEvent.press(sheet.getByTestId('your-call-take-break'));
    const breakSheet = within(await screen.findByTestId('take-break'));
    for (const line of [
      'Your partnership and your room stay as they are.',
      '\u2068Maya\u2069 will see that you’re taking a break.',
      'Meanwhile, you can ask to meet someone new.',
      'No reason and no end date. You both decide when to return.',
      'To stop new introductions altogether, pause them in Settings.',
    ])
      expect(breakSheet.getByText(line)).toBeOnTheScreen();
    expect(breakSheet.queryByRole('textbox')).toBeNull(); // no reason is asked
    await fireEvent.press(breakSheet.getByTestId('take-break-cancel'));
    expect(mocked.setBreak).not.toHaveBeenCalled();
    expect(await screen.findByTestId('your-call')).toBeOnTheScreen();
  });

  test('starting the break saves it and closes; the room then says so calmly', async () => {
    await show(<RoomScreen />);
    const sheet = await openYourCall();
    await fireEvent.press(sheet.getByTestId('your-call-take-break'));
    mocked.room.mockResolvedValue(room({ on_break: true }));
    await fireEvent.press(await screen.findByTestId('take-break-confirm'));
    await waitFor(() => expect(mocked.setBreak).toHaveBeenCalledWith('room-1', true));
    expect(await screen.findByTestId('room-my-break')).toHaveTextContent(/You’re on a break\./);
    expect(screen.queryByTestId('take-break')).toBeNull();
  });

  test('a failed start is said in the sheet and nothing changes', async () => {
    mocked.setBreak.mockRejectedValue(new Error('down'));
    await show(<RoomScreen />);
    const sheet = await openYourCall();
    await fireEvent.press(sheet.getByTestId('your-call-take-break'));
    await fireEvent.press(await screen.findByTestId('take-break-confirm'));
    expect(await screen.findByTestId('take-break-error')).toHaveTextContent('That didn’t work. Try again.');
    expect(screen.queryByTestId('room-my-break')).toBeNull();
  });

  test('after a failed start, Cancel and opening it again shows no old error', async () => {
    mocked.setBreak.mockRejectedValue(new Error('down'));
    await show(<RoomScreen />);
    let sheet = await openYourCall();
    await fireEvent.press(sheet.getByTestId('your-call-take-break'));
    await fireEvent.press(await screen.findByTestId('take-break-confirm'));
    await screen.findByTestId('take-break-error');
    await fireEvent.press(screen.getByTestId('take-break-cancel'));
    await waitFor(() => expect(screen.queryByTestId('take-break-error')).toBeNull());
    sheet = await openYourCall();
    await fireEvent.press(sheet.getByTestId('your-call-take-break'));
    await screen.findByTestId('take-break-confirm');
    expect(screen.queryByTestId('take-break-error')).toBeNull();
  });

  test('the pause link goes to Settings', async () => {
    await show(<RoomScreen />);
    const sheet = await openYourCall();
    await fireEvent.press(sheet.getByTestId('your-call-take-break'));
    await fireEvent.press(await screen.findByTestId('take-break-settings'));
    expect(mockRouter.push).toHaveBeenCalledWith('/profile');
  });

  test('on a break, the tile is "I’m ready to come back", which signals readiness', async () => {
    mocked.room.mockResolvedValue(room({ on_break: true }));
    await show(<RoomScreen />);
    const sheet = await openYourCall();
    expect(sheet.queryByTestId('your-call-take-break')).toBeNull();
    await fireEvent.press(sheet.getByTestId('your-call-end-break'));
    await waitFor(() => expect(mocked.setBreak).toHaveBeenCalledWith('room-1', false));
  });
});

describe('the room', () => {
  test('yours: "You’re on a break" with "I’m ready to come back" and, with a place, "Meet someone new"', async () => {
    mocked.room.mockResolvedValue(room({ on_break: true }));
    await show(<RoomScreen />);
    const line = within(await screen.findByTestId('room-my-break'));
    expect(line.getByText('You’re on a break.')).toBeOnTheScreen();
    await fireEvent.press(await line.findByTestId('room-break-meet'));
    expect(mockRouter.push).toHaveBeenCalledWith('/finding?format=partner');
    await fireEvent.press(line.getByTestId('room-break-back'));
    await waitFor(() => expect(mocked.setBreak).toHaveBeenCalledWith('room-1', false));
    // No countdown, guilt or reminder to return.
    expect(screen.queryByText(/days?|hours?|left|miss|come back soon|remind/i)).toBeNull();
  });

  test('theirs: "Maya is taking a break", "Meet someone new" for yourself, and no "I’m ready to come back"', async () => {
    mocked.room.mockResolvedValue(room({ partner_on_break: true }));
    await show(<RoomScreen />);
    const line = within(await screen.findByTestId('room-their-break'));
    expect(line.getByText('\u2068Maya\u2069 is taking a break.')).toBeOnTheScreen();
    // The id Maestro pins: the whole line is exactly the approved sentence, nothing added.
    expect(line.getByTestId('room-break-text')).toHaveTextContent(/^\u2068Maya\u2069 is taking a break\.$/);
    expect(line.queryByTestId('room-break-back')).toBeNull();
    expect(await line.findByTestId('room-break-meet')).toBeOnTheScreen();
    expect(screen.queryByText(ABOUT_THE_OTHER)).toBeNull();
  });

  test('without a place (the cap), no "Meet someone new"', async () => {
    mocked.matching.mockResolvedValue(
      matching([{ chosen: true, state: 'matched', room_for_another: false, at_cap: false }]),
    );
    mocked.room.mockResolvedValue(room({ on_break: true }));
    await show(<RoomScreen />);
    await screen.findByTestId('room-my-break');
    await waitFor(() => expect(mocked.matching).toHaveBeenCalled());
    expect(screen.queryByTestId('room-break-meet')).toBeNull();
  });

  test('no break: no line', async () => {
    await show(<RoomScreen />);
    await screen.findByTestId('room-title');
    expect(screen.queryByTestId('room-my-break')).toBeNull();
    expect(screen.queryByTestId('room-their-break')).toBeNull();
  });

  test('Arabic: «استراحة» on both sides, with the name isolated', async () => {
    await switchToArabic();
    mocked.room.mockResolvedValue(room({ partner_on_break: true }));
    const first = await show(<RoomScreen />);
    expect(await screen.findByText('\u2068Maya\u2069 في استراحة.')).toBeOnTheScreen();
    expect(screen.getByText('التعرّف إلى أحد جديد')).toBeOnTheScreen();
    await first.unmount();
    mocked.room.mockResolvedValue(room({ on_break: true }));
    await show(<RoomScreen />);
    expect(await screen.findByText('أنت في استراحة.')).toBeOnTheScreen();
    expect(screen.getByText('أنا مستعد للعودة')).toBeOnTheScreen();
  });
});

describe('Talk and Finding', () => {
  test('Talk: partners on a break say so, quieter, after the others', async () => {
    mocked.rooms.mockResolvedValue([
      roomItem({ id: 'room-k', others: [person({ user_id: 'k', display_name: 'Karim' })] }),
      roomItem({ on_break: true }),
      roomItem({
        id: 'room-s',
        others: [person({ user_id: 's', display_name: 'Salma' })],
        partner_on_break: true,
      }),
    ]);
    await show(<TalkScreen />);
    expect(await screen.findByTestId('talk-room-room-k')).toHaveTextContent(/Partner$/);
    expect(screen.getByTestId('talk-room-room-1')).toHaveTextContent(/you’re on a break/);
    expect(screen.getByTestId('talk-room-room-s')).toHaveTextContent(/Partner · on a break/);
    expect(screen.getAllByRole('button').map((row) => row.props.testID as string)).toEqual([
      'talk-room-room-k',
      'talk-room-room-1',
      'talk-room-room-s',
      'talk-meet-new',
    ]);
  });

  test('Finding at the active limit: said calmly, and no search is offered', async () => {
    mockParams.current = { format: 'partner' };
    mocked.matching.mockResolvedValue(
      matching([
        { chosen: true, state: 'matched', room_for_another: false, at_cap: false },
        { format: 'circle', chosen: true },
      ]),
    );
    await show(<FindingScreen />);
    expect(await screen.findByTestId('finding-status')).toHaveTextContent(
      'You can have 1 active partner. Take a break or end a partnership to meet someone new.',
    );
    expect(screen.queryByTestId('finding-start')).toBeNull();
    expect(mocked.changeMatching).not.toHaveBeenCalled();
  });

  test('Finding with a partner and no break: no search either', async () => {
    mockParams.current = { format: 'partner' };
    mocked.matching.mockResolvedValue(
      matching([{ chosen: true, state: 'matched', room_for_another: false }]),
    );
    await show(<FindingScreen />);
    expect(await screen.findByTestId('finding-status')).toHaveTextContent(
      'You can have 1 active partner. Take a break or end a partnership to meet someone new.',
    );
    expect(screen.queryByTestId('finding-start')).toBeNull();
  });

  test('Finding during a break: the search is there', async () => {
    mockParams.current = { format: 'partner' };
    await show(<FindingScreen />);
    expect(await screen.findByTestId('finding-start')).toBeOnTheScreen();
  });
});

test.each(['en', 'ar'])('ready, withdraw and answer the other person in %s', async (lang) => {
  const ar = lang === 'ar';
  if (ar) await switchToArabic();
  mocked.room.mockResolvedValue(room({ on_break: true, ready: true }));
  const first = await show(<RoomScreen />);
  expect(await screen.findByTestId('room-break-text')).toHaveTextContent(
    ar ? /أخبرنا .*Maya.* برغبتك في العودة/ : /We told .*Maya.* you’re ready/,
  );
  await fireEvent.press(screen.getByTestId('room-break-back'));
  await waitFor(() => expect(mocked.setBreak).toHaveBeenCalledWith('room-1', 'withdraw'));
  await first.unmount();
  mocked.room.mockResolvedValue(room({ partner_on_break: true, partner_ready: true }));
  await show(<RoomScreen />);
  expect(await screen.findByTestId('room-break-text')).toHaveTextContent(
    ar ? /يرغب .*Maya.* في العودة/ : /Maya.* is ready to come back/,
  );
  await fireEvent.press(screen.getByText(ar ? 'أرغب في العودة أيضًا' : 'I’m ready too'));
  await waitFor(() => expect(mocked.setBreak).toHaveBeenCalledWith('room-1', false));
});
test.each(['partner_active', 'answer_introduction'])('only my capacity error %s', async (code) => {
  mocked.room.mockResolvedValue(room({ on_break: true }));
  mocked.setBreak.mockRejectedValue(new ApiError(409, code, 'hidden detail'));
  await show(<RoomScreen />);
  await fireEvent.press(await screen.findByTestId('room-break-back'));
  expect(await screen.findByTestId('room-break-error')).toHaveTextContent(
    code === 'partner_active' ? /You have 1 active partner/ : /Answer your open introduction first/,
  );
  expect(screen.queryByText(/hidden detail/)).toBeNull();
});
