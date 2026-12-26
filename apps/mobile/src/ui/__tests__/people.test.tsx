import { color, palette, tone as tones } from '@heloyu/design-tokens';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import { AccessibilityInfo, Animated, useWindowDimensions } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { setRTLLayout, switchToArabic } from '@/test-support/rtl';

import { ChoicePair } from '../choice-pair';
import { CircleSeats, seatTone } from '../circle-seats';
import { FloatingNavBar } from '../floating-nav-bar';
import { HelloBubble } from '../hello-bubble';
import { PairHero } from '../pair-hero';
import { initialOf, PersonBubble, TestLabel } from '../person-bubble';
import { FSI, PDI } from '../script';
import { LARGE_TEXT_SCALE } from '../theme';
import { WaitingRings } from '../waiting-rings';

jest.mock('react-native/Libraries/Utilities/useWindowDimensions', () => ({
  __esModule: true,
  default: jest.fn(() => ({ width: 390, height: 844, scale: 2, fontScale: 1 })),
}));
const dimensions = jest.mocked(useWindowDimensions);

const metrics = {
  frame: { x: 0, y: 0, width: 390, height: 844 },
  insets: { top: 47, left: 0, right: 0, bottom: 34 },
};
const withSafeArea = (node: React.ReactElement) => (
  <SafeAreaProvider initialMetrics={metrics}>{node}</SafeAreaProvider>
);

const reduceMotion = (value: boolean) =>
  jest.spyOn(AccessibilityInfo, 'isReduceMotionEnabled').mockResolvedValue(value);

describe('PersonBubble', () => {
  test('one initial in the person’s colour, named for screen readers; a photo replaces the initial', async () => {
    await render(
      <>
        <PersonBubble name="omar khaled" tone="partner" testID="omar" />
        <PersonBubble name="لينا" tone="you" testID="lina" />
        <PersonBubble name="Maya" imageUri="https://example.test/p.jpg" testID="photo" />
      </>,
    );
    expect(screen.getByRole('image', { name: 'omar khaled' })).toBeOnTheScreen();
    expect(screen.getByText('O', { includeHiddenElements: true })).toBeOnTheScreen();
    expect(screen.getByText('ل', { includeHiddenElements: true })).toBeOnTheScreen();
    expect(screen.queryByText('M', { includeHiddenElements: true })).toBeNull(); // the photo, not an initial
    expect(screen.getByTestId('omar').children[0]).toHaveStyle({ backgroundColor: palette.deepTeal });
    expect(screen.getByTestId('lina').children[0]).toHaveStyle({ backgroundColor: palette.tangerine });
  });

  test('initialOf takes one grapheme and uppercases scripts with case', () => {
    expect(initialOf('  zoë ')).toBe('Z');
    expect(initialOf('عمر')).toBe('ع');
    expect(initialOf('👋 hi')).toBe('👋');
    expect(initialOf('')).toBe('');
  });

  test('test people carry a visible "Test" label and say so to screen readers, in English and Arabic', async () => {
    await render(<PersonBubble name="Samir" test />);
    expect(screen.getByRole('image', { name: 'Samir, a test person' })).toBeOnTheScreen();
    expect(screen.getByText('Test', { includeHiddenElements: true })).toBeOnTheScreen();
  });

  test('the "Test" label reads تجريبي in Arabic', async () => {
    await switchToArabic();
    await render(<TestLabel testID="ar-label" />);
    expect(screen.getByTestId('ar-label')).toHaveTextContent('تجريبي');
  });

  test('decorative copies are hidden from screen readers', async () => {
    await render(<PersonBubble name="Hidden twin" decorative />);
    expect(screen.queryByRole('image', { name: 'Hidden twin' })).toBeNull();
  });
});

describe('HelloBubble', () => {
  test('the hello is isolated and sits in the speaker’s colour; large for the hero', async () => {
    await render(
      <>
        <HelloBubble text="أحب الأسئلة بلا جواب" tone="partner" testID="hello" />
        <HelloBubble text="Hi there" tone="you" author="Lina" size="large" testID="large" />
      </>,
    );
    expect(screen.getByText(`${FSI}أحب الأسئلة بلا جواب${PDI}`)).toHaveStyle({ writingDirection: 'rtl' });
    expect(screen.getByTestId('hello')).toHaveStyle({ backgroundColor: palette.deepTeal });
    expect(screen.getByTestId('large')).toHaveStyle({ backgroundColor: palette.tangerine });
    expect(screen.getByText('Lina')).toBeOnTheScreen();
    expect(screen.getByText(`${FSI}Hi there${PDI}`)).toHaveStyle({ fontSize: 22 });
  });
});

describe('ChoicePair', () => {
  const quiet = { label: 'Not now', onPress: jest.fn(), testID: 'quiet' };
  const main = { label: 'Say hello', onPress: jest.fn(), testID: 'main' };

  test('two equal choices side by side, quiet first; the note sits under them', async () => {
    await render(<ChoicePair quiet={quiet} main={main} note="About a day left" />);
    const buttons = screen.getAllByRole('button');
    expect(buttons.map((button) => button.props.accessibilityLabel)).toEqual(['Not now', 'Say hello']);
    expect(screen.getByTestId('quiet')).toHaveStyle({ minHeight: 56 });
    expect(screen.getByTestId('main')).toHaveStyle({ minHeight: 56, backgroundColor: palette.tangerine });
    expect(screen.getByText('About a day left')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('main'));
    expect(main.onPress).toHaveBeenCalledTimes(1);
    expect(quiet.onPress).not.toHaveBeenCalled();
  });

  test('fills the width it is given, even in a row (Screen footers are rows), so labels are never cut', async () => {
    await render(<ChoicePair quiet={quiet} main={main} testID="pair" />);
    expect(screen.getByTestId('pair')).toHaveStyle({ width: '100%' });
  });

  test('with large text they stack, main first, so neither label is squeezed', async () => {
    dimensions.mockReturnValue({ width: 390, height: 844, scale: 2, fontScale: LARGE_TEXT_SCALE });
    await render(<ChoicePair quiet={quiet} main={main} />);
    const buttons = screen.getAllByRole('button');
    expect(buttons.map((button) => button.props.accessibilityLabel)).toEqual(['Say hello', 'Not now']);
  });
});

describe('PairHero', () => {
  test('me in tangerine at the start, them in teal, equal size; still entrance settles at once', async () => {
    const settled = jest.fn();
    await render(
      <PairHero
        me={{ name: 'Lina' }}
        them={{ name: 'Omar', test: true }}
        size={120}
        onSettled={settled}
        testID="pair"
      />,
    );
    expect(screen.getByTestId('pair-me').children[0]).toHaveStyle({
      backgroundColor: palette.tangerine,
      width: 120,
    });
    expect(screen.getByTestId('pair-them').children[0]).toHaveStyle({
      backgroundColor: palette.deepTeal,
      width: 120,
    });
    expect(screen.getByRole('image', { name: 'Omar, a test person' })).toBeOnTheScreen();
    expect(settled).toHaveBeenCalledTimes(1);
  });

  test('the entrance plays once and reports when it has settled', async () => {
    jest.useFakeTimers();
    reduceMotion(false);
    const spring = jest.spyOn(Animated, 'spring');
    const settled = jest.fn();
    await render(
      <PairHero me={{ name: 'Lina' }} them={{ name: 'Omar' }} entrance="arrive" onSettled={settled} />,
    );
    await act(async () => {
      jest.advanceTimersByTime(700);
    });
    expect(spring).toHaveBeenCalledTimes(1);
    expect(spring.mock.calls[0]?.[1]).toMatchObject({ toValue: 1, useNativeDriver: true });
    expect(settled).toHaveBeenCalledTimes(1);
    jest.useRealTimers();
  });

  test('with reduce motion nothing moves', async () => {
    reduceMotion(true);
    const spring = jest.spyOn(Animated, 'spring');
    await render(<PairHero me={{ name: 'Lina' }} them={{ name: 'Omar' }} entrance="together" />);
    await act(async () => {});
    expect(spring).not.toHaveBeenCalled();
  });
});

describe('WaitingRings', () => {
  test('three soft rings around the centre, hidden from screen readers; they breathe while active', async () => {
    reduceMotion(false);
    const loop = jest.spyOn(Animated, 'loop');
    await render(
      <WaitingRings testID="rings">
        <PersonBubble name="Lina" tone="you" />
      </WaitingRings>,
    );
    await act(async () => {});
    expect(screen.getByTestId('rings-ring-0', { includeHiddenElements: true })).toHaveStyle({
      backgroundColor: color.youSurface,
    });
    expect(screen.getByTestId('rings-ring-2', { includeHiddenElements: true })).toBeTruthy();
    expect(screen.queryByRole('image', { name: 'Lina' })).toBeNull(); // the whole hero is decorative
    expect(loop).toHaveBeenCalled();
  });

  test('paused or with reduce motion they hold still', async () => {
    reduceMotion(true);
    const loop = jest.spyOn(Animated, 'loop');
    await render(
      <>
        <WaitingRings active={false}>
          <></>
        </WaitingRings>
        <WaitingRings>
          <></>
        </WaitingRings>
      </>,
    );
    await act(async () => {});
    expect(loop).not.toHaveBeenCalled();
  });
});

describe('CircleSeats', () => {
  test('five seats, people in their colours and free seats tinted; one spoken summary', async () => {
    reduceMotion(true);
    await render(
      <CircleSeats
        seats={[{ name: 'Lina', tone: 'you' }, { name: 'Omar' }, { name: 'Sara' }, null]}
        accessibilityLabel="3 of 5 seats taken"
        testID="seats"
      />,
    );
    expect(screen.getByRole('image', { name: '3 of 5 seats taken' })).toBeOnTheScreen();
    expect(screen.getAllByTestId(/^seats-person-/, { includeHiddenElements: true })).toHaveLength(3);
    expect(screen.getAllByTestId(/^seats-free-/, { includeHiddenElements: true })).toHaveLength(2);
  });

  test('seat colours: me first in tangerine, then teal, sun, sky and peach; never lilac', () => {
    expect([0, 1, 2, 3, 4].map((index) => seatTone(index, true))).toEqual([
      'you',
      'partner',
      'sun',
      'sky',
      'peach',
    ]);
    expect(seatTone(0, false)).toBe('partner');
    for (let index = 0; index < 10; index++) expect(seatTone(index, false)).not.toBe('ai');
  });

  test('seats mirror in Arabic', async () => {
    reduceMotion(true);
    await render(<CircleSeats seats={[null, null]} accessibilityLabel="free" testID="ltr" size={200} />);
    const ltrLeft = screen.getByTestId('ltr-free-1', { includeHiddenElements: true }).props.style;
    setRTLLayout();
    await render(<CircleSeats seats={[null, null]} accessibilityLabel="free" testID="rtl" size={200} />);
    const rtlLeft = screen.getByTestId('rtl-free-1', { includeHiddenElements: true }).props.style;
    const left = (style: unknown) =>
      (Array.isArray(style) ? Object.assign({}, ...style) : style).left as number;
    expect(left(rtlLeft) + left(ltrLeft)).toBeCloseTo(200 - 60, 0); // mirrored across the centre
  });
});

describe('FloatingNavBar', () => {
  test('three tabs, the current one selected and labelled; navigating reports the place', async () => {
    const onNavigate = jest.fn();
    await render(withSafeArea(<FloatingNavBar current="people" onNavigate={onNavigate} />));
    const list = screen.getByLabelText('Main');
    expect(list.props.accessibilityRole).toBe('tablist');
    expect(screen.getByRole('tab', { name: 'People' })).toBeSelected();
    expect(screen.getByRole('tab', { name: 'Talk' })).not.toBeSelected();
    expect(screen.getByRole('tab', { name: 'Explore' })).not.toBeSelected();
    await fireEvent.press(screen.getByRole('tab', { name: 'Explore' }));
    expect(onNavigate).toHaveBeenCalledWith('explore');
    expect(screen.queryByTestId('nav-talk-badge')).toBeNull();
  });

  test('a badge only for a real count, included in the spoken label', async () => {
    await render(withSafeArea(<FloatingNavBar current="talk" onNavigate={jest.fn()} talkBadge={3} />));
    expect(screen.getByTestId('nav-talk-badge')).toHaveTextContent('3');
    expect(screen.getByRole('tab', { name: 'Talk, 3 new' })).toBeSelected();
    await render(withSafeArea(<FloatingNavBar current="talk" onNavigate={jest.fn()} talkBadge={0} />));
    expect(screen.queryByTestId('nav-talk-badge')).toBeNull(); // 0 is not a count to show
    expect(screen.getByRole('tab', { name: 'Talk' })).toBeSelected();
  });

  test('sits above the gesture area; touch targets reach 48 dp; labels in Arabic', async () => {
    await switchToArabic();
    await render(withSafeArea(<FloatingNavBar current="explore" onNavigate={jest.fn()} />));
    expect(screen.getByTestId('nav-bar')).toHaveStyle({ bottom: 34 + 16 });
    expect(screen.getByRole('tab', { name: 'اكتشف' })).toHaveStyle({ minHeight: 48 });
    expect(screen.getByRole('tab', { name: 'الناس' })).toBeOnTheScreen();
    expect(tones.ink.background).toBe(palette.ink);
  });
});
