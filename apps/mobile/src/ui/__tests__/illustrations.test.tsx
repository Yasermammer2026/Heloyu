import { render, screen } from '@testing-library/react-native';

import { setRTLLayout } from '@/test-support/rtl';

import {
  bubblePath,
  ConversationArt,
  FarewellArt,
  MailArt,
  PauseArt,
  SafetyArt,
  WaitingArt,
} from '../illustrations';

const all = { ConversationArt, FarewellArt, MailArt, PauseArt, SafetyArt, WaitingArt };

test.each(Object.entries(all))(
  '%s is decorative: hidden from screen readers, 3:2 frame',
  async (_name, Art) => {
    await render(<Art width={240} testID="art" />);
    const frame = screen.getByTestId('art', { includeHiddenElements: true });
    expect(frame).toHaveProp('accessibilityElementsHidden', true);
    expect(frame).toHaveProp('importantForAccessibility', 'no-hide-descendants');
    expect(frame).toHaveStyle({ width: 240, height: 160 });
  },
);

const drawing = (testID: string) =>
  screen.getByTestId(`${testID}-drawing`, { includeHiddenElements: true }).props as { matrix?: number[] };

test('conversations mirror in Arabic; a symmetric pause does not', async () => {
  await render(<ConversationArt testID="talk" />);
  expect(drawing('talk').matrix).toBeUndefined();
  setRTLLayout();
  await render(
    <>
      <ConversationArt testID="talk" />
      <PauseArt testID="pause" />
    </>,
  );
  // Flipped horizontally across the 240-unit frame.
  expect(drawing('talk').matrix).toEqual([-1, 0, 0, 1, 240, 0]);
  expect(drawing('pause').matrix).toBeUndefined();
});

test('bubble paths have three round corners and a tight tail corner', () => {
  const start = bubblePath(0, 0, 100, 60, 'bottomStart');
  expect(start).toMatch(/^M25,0 H75 A25,25 /);
  // The bottom-start (tail) corner uses the 6-unit radius; the bottom-end corner stays round.
  expect(start).toContain('A6,6 0 0 1 0,54');
  expect(start).toContain('A25,25 0 0 1 75,60');
  const end = bubblePath(0, 0, 100, 60, 'bottomEnd');
  expect(end).toContain('A6,6 0 0 1 94,60');
  const none = bubblePath(0, 0, 100, 60, 'none');
  expect(none).not.toContain('A6,6');
});
