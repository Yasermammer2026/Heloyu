import { color, palette } from '@heloyu/design-tokens';
import { fireEvent, render, screen } from '@testing-library/react-native';
import { Shield, Trash } from '../icons';
import { Text as RNText } from 'react-native';

import { switchToArabic } from '@/test-support/rtl';

import { Avatar, initialsOf } from '../avatar';
import { Card, ListGroup, ListRow } from '../card';
import { ChatPrompt } from '../chat-prompt';
import { ProgressDots, StepHeader } from '../progress';
import { FSI, PDI } from '../script';
import { VisibilityPill } from '../visibility-pill';

describe('Card', () => {
  test('surface cards are outlined; toned cards are filled with an optional bubble tail', async () => {
    await render(
      <>
        <Card testID="plain" />
        <Card testID="promise" tone="partner" tail="bottomStart" />
        <Card testID="forced" tone="sun" bordered />
      </>,
    );
    expect(screen.getByTestId('plain')).toHaveStyle({
      backgroundColor: palette.white,
      borderColor: color.border,
    });
    expect(screen.getByTestId('promise')).toHaveStyle({
      backgroundColor: palette.deepTeal,
      borderBottomStartRadius: 6,
    });
    expect(screen.getByTestId('promise')).not.toHaveStyle({ borderWidth: 1.5 });
    expect(screen.getByTestId('forced')).toHaveStyle({ borderWidth: 1.5 });
  });
});

describe('ListGroup and ListRow', () => {
  test('rows are separated by dividers; pressable rows are named buttons with their value', async () => {
    const onPress = jest.fn();
    await render(
      <ListGroup testID="group">
        <ListRow title="Verification" value="ID ✓" icon={Shield} onPress={onPress} />
        <ListRow title="University" value="Kestrel" />
        <ListRow title="Delete account" icon={Trash} tone="danger" onPress={jest.fn()} testID="delete" />
      </ListGroup>,
    );
    expect(screen.getByTestId('group').children).toHaveLength(5); // 3 rows + 2 dividers
    await fireEvent.press(screen.getByRole('button', { name: 'Verification, ID ✓' }));
    expect(onPress).toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: /University/ })).toBeNull();
    expect(screen.getByText('Kestrel')).toHaveStyle({ color: color.textMuted });
    expect(screen.getByText('Delete account')).toHaveStyle({ color: color.danger });
    expect(screen.getByTestId('delete')).toHaveStyle({ minHeight: 56 });
  });

  test('a trailing control sits at the end of the row', async () => {
    await render(<ListRow title="Circle replies" trailing={<RNText>switch</RNText>} />);
    expect(screen.getByText('switch')).toBeOnTheScreen();
  });
});

describe('Avatar', () => {
  test.each([
    ['Lina', 'L'],
    ['lina byrne', 'LB'],
    ['  Omar  Haddad  Saleh ', 'OH'],
    ['لينا حداد', 'ل'],
    ['', ''],
    ['😀 Sam', '😀S'],
  ])('initials of %p are %p', (name, expected) => expect(initialsOf(name)).toBe(expected));

  test('initials fallback in the ring colour, named for screen readers', async () => {
    await render(<Avatar name="Lina" ringTone="partner" testID="a" />);
    expect(screen.getByRole('image', { name: 'Lina' })).toHaveStyle({
      borderColor: palette.deepTeal,
      opacity: 1,
    });
    expect(screen.getByText('L')).toHaveStyle({ color: palette.white });
  });

  test('away people are faded and announced as away, in English and Arabic', async () => {
    await render(<Avatar name="Omar" away />);
    expect(screen.getByRole('image', { name: 'Omar, away' })).toHaveStyle({ opacity: 0.45 });
    await screen.unmount();
    await switchToArabic();
    await render(<Avatar name="عمر" away />);
    expect(screen.getByRole('image', { name: 'عمر، غير متواجد' })).toBeOnTheScreen();
  });

  test('a portrait replaces the initials', async () => {
    await render(<Avatar name="Sam" imageUri="https://example.invalid/sam.webp" />);
    expect(screen.queryByText('S')).toBeNull();
  });
});

describe('ProgressDots and StepHeader', () => {
  test('a progress bar with its step announced in English', async () => {
    await render(<ProgressDots total={4} current={2} testID="p" />);
    const bar = screen.getByRole('progressbar', { name: 'Step 2 of 4' });
    expect(bar).toHaveAccessibilityValue({ min: 1, max: 4, now: 2 });
    expect(bar.children).toHaveLength(4);
  });

  test('out-of-range steps are clamped', async () => {
    await render(
      <>
        <ProgressDots total={4} current={9} testID="high" />
        <ProgressDots total={4} current={0} testID="low" />
      </>,
    );
    expect(screen.getByTestId('high')).toHaveAccessibilityValue({ now: 4 });
    expect(screen.getByTestId('low')).toHaveAccessibilityValue({ now: 1 });
  });

  test('Arabic: translated step label and a back button', async () => {
    await switchToArabic();
    const onBack = jest.fn();
    await render(<StepHeader total={4} current={3} onBack={onBack} />);
    expect(screen.getByRole('progressbar', { name: 'الخطوة 3 من 4' })).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'رجوع' }));
    expect(onBack).toHaveBeenCalled();
    expect(screen.getByTestId('icon-button-icon')).toHaveStyle({ transform: [{ scaleX: -1 }] });
  });

  test('the first step has no back button', async () => {
    await render(<StepHeader total={4} current={1} />);
    expect(screen.queryByRole('button')).toBeNull();
  });
});

describe('ChatPrompt', () => {
  test('question in an ink bubble, answer in the person’s tangerine bubble', async () => {
    await render(<ChatPrompt question="Where’s home?" answer="Dublin" testID="c" />);
    expect(screen.getByText('Where’s home?')).toHaveStyle({ color: palette.paper });
    expect(screen.getByText(`${FSI}Dublin${PDI}`)).toBeOnTheScreen();
  });

  test('optional questions say so; custom answer content replaces the bubble', async () => {
    await render(
      <ChatPrompt question="A photo?" optional>
        <RNText>picker</RNText>
      </ChatPrompt>,
    );
    expect(screen.getByText('  Optional')).toHaveStyle({ color: palette.pebble });
    expect(screen.getByText('picker')).toBeOnTheScreen();
  });

  test('an Arabic answer in the English UI is isolated and right-aligned', async () => {
    await render(<ChatPrompt question="Why Arabic?" answer="لأتحدث مع عائلات مرضاي" />);
    expect(screen.getByText(`${FSI}لأتحدث مع عائلات مرضاي${PDI}`)).toHaveStyle({
      textAlign: 'right',
      writingDirection: 'rtl',
    });
  });

  test('answers sit at the end of the bubble (V3 p. 5), including Latin answers', async () => {
    await render(<ChatPrompt question="Where’s home?" answer="Dublin" />);
    expect(screen.getByText(`${FSI}Dublin${PDI}`)).toHaveStyle({
      textAlign: 'right',
      writingDirection: 'ltr',
    });
  });
});

describe('VisibilityPill', () => {
  test.each([
    ['matches', 'Matches', palette.deepTeal, palette.white],
    ['close', 'Close', palette.sun, palette.ink],
    ['hidden', 'Hidden', palette.sand, palette.stone],
  ] as const)(
    '%s tier: label, colours and spoken description',
    async (tier, label, background, foreground) => {
      const onPress = jest.fn();
      await render(<VisibilityPill tier={tier} field="Home" onPress={onPress} />);
      const pill = screen.getByRole('button', { name: `Who sees Home: ${label}` });
      expect(pill).toHaveStyle({ backgroundColor: background });
      expect(pill).toHaveProp('accessibilityHint', 'Changes who can see this line');
      expect(screen.getByText(label)).toHaveStyle({ color: foreground });
      await fireEvent.press(pill);
      expect(onPress).toHaveBeenCalled();
    },
  );

  test('read-only pill is disabled; Arabic labels', async () => {
    await switchToArabic();
    await render(<VisibilityPill tier="hidden" field="العمر" />);
    const pill = screen.getByRole('button', { name: 'من يرى العمر: مخفي' });
    expect(pill).toBeDisabled();
    expect(pill).toHaveProp('accessibilityHint', 'يغيّر من يمكنه رؤية هذا السطر');
  });
});

describe('ListRow at large text sizes', () => {
  test('below 150% the value sits at the end on one line', async () => {
    // React Native's Jest preset reports fontScale 2 by default, so set the normal size explicitly.
    const rn = jest.requireActual<typeof import('react-native')>('react-native');
    jest
      .spyOn(rn, 'useWindowDimensions')
      .mockReturnValue({ width: 411, height: 914, scale: 2.6, fontScale: 1.3 });
    await render(<ListRow title="Quiet hours" value="22:00 – 8:00" testID="row" />);
    expect(screen.queryByTestId('row-stack')).toBeNull();
    expect(screen.getByText('22:00 – 8:00')).toHaveProp('numberOfLines', 1);
  });

  test('from 150% the value stacks under the title and is never truncated', async () => {
    const rn = jest.requireActual<typeof import('react-native')>('react-native');
    jest
      .spyOn(rn, 'useWindowDimensions')
      .mockReturnValue({ width: 411, height: 914, scale: 2.6, fontScale: 2 });
    await render(<ListRow title="Quiet hours" value="22:00 – 8:00" testID="row" />);
    expect(screen.getByTestId('row-stack')).toHaveTextContent('Quiet hours22:00 – 8:00');
    expect(screen.getByText('22:00 – 8:00')).not.toHaveProp('numberOfLines', 1);
  });
});
