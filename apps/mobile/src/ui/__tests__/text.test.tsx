import { color, palette, typography } from '@heloyu/design-tokens';
import { render, screen } from '@testing-library/react-native';
import { Text as RNText } from 'react-native';

import { setRTLLayout } from '@/test-support/rtl';

import { FSI, PDI } from '../script';
import { BidiText, Text } from '../text';
import { LARGER_TEXT_SCALE, useTextScale } from '../text-scale';

// Body reading text: 16 dp on a 1.5 line (24); Arabic lines are taller by the token's scale (30).
const BODY_LINE = typography.scale.body.lineHeight;
const ARABIC_BODY_LINE = Math.round(BODY_LINE * typography.arabicLineHeightScale);

describe('Text', () => {
  test('"Larger text" scales every size and line height, and turns back off', async () => {
    useTextScale.getState().setLarger(true);
    try {
      await render(<Text>Bigger, please.</Text>);
      expect(screen.getByText('Bigger, please.')).toHaveStyle({
        fontSize: 16 * LARGER_TEXT_SCALE,
        lineHeight: BODY_LINE * LARGER_TEXT_SCALE,
      });
    } finally {
      useTextScale.getState().setLarger(false);
    }
    expect(useTextScale.getState().scale).toBe(1);
  });

  test('Latin text uses Figtree at the body size by default', async () => {
    await render(<Text>Light to talk and read.</Text>);
    expect(screen.getByText('Light to talk and read.')).toHaveStyle({
      fontFamily: 'Figtree_400Regular',
      fontSize: 16,
      lineHeight: BODY_LINE,
      color: color.text,
      textAlign: 'left',
    });
  });

  test('Arabic text uses IBM Plex Sans Arabic, taller lines and no letter spacing', async () => {
    await render(<Text variant="overline">مرحباً بك</Text>);
    expect(screen.getByText('مرحباً بك')).toHaveStyle({
      fontFamily: 'IBMPlexSansArabic_700Bold',
      lineHeight: 20,
      letterSpacing: 0,
    });
  });

  test('mixed text renders one span per script with its own family', async () => {
    await render(<Text testID="mixed">{'Lina: مرحبا'}</Text>);
    expect(screen.getByTestId('mixed')).toHaveStyle({
      fontFamily: 'Figtree_400Regular',
      lineHeight: ARABIC_BODY_LINE,
    });
    expect(screen.getByText('Lina: ')).toHaveStyle({ fontFamily: 'Figtree_400Regular' });
    expect(screen.getByText('مرحبا')).toHaveStyle({ fontFamily: 'IBMPlexSansArabic_400Regular' });
  });

  test('a Latin title uses Bricolage Grotesque; an Arabic title and mixed runs keep their own families', async () => {
    await render(
      <>
        <Text variant="title">Finding your people</Text>
        <Text variant="title">نبحث عن ناسك</Text>
        <Text variant="headline" testID="mixed-title">
          {'Lina, مرحبا'}
        </Text>
      </>,
    );
    expect(screen.getByText('Finding your people')).toHaveStyle({
      fontFamily: 'BricolageGrotesque_800ExtraBold',
    });
    expect(screen.getByText('نبحث عن ناسك')).toHaveStyle({ fontFamily: 'IBMPlexSansArabic_700Bold' });
    expect(screen.getByText('Lina, ')).toHaveStyle({ fontFamily: 'BricolageGrotesque_800ExtraBold' });
    expect(screen.getByText('مرحبا')).toHaveStyle({ fontFamily: 'IBMPlexSansArabic_700Bold' });
  });

  test('display, title and headline are announced as headings; body is not', async () => {
    await render(
      <>
        <Text variant="display">Bold to call.</Text>
        <Text variant="title">Quiet, for now.</Text>
        <Text variant="headline">Our promise</Text>
        <Text>First hellos land here.</Text>
      </>,
    );
    expect(screen.getAllByRole('header')).toHaveLength(3);
    expect(screen.getByText('Bold to call.')).toHaveStyle({
      fontFamily: 'BricolageGrotesque_800ExtraBold',
      fontSize: 36,
    });
  });

  test('tone, explicit colour, weight, alignment and overline case', async () => {
    await render(
      <>
        <Text tone="muted">muted</Text>
        <Text tone="danger">danger</Text>
        <Text color={palette.violet}>violet</Text>
        <Text weight={700}>bold</Text>
        <Text align="center">centre</Text>
        <Text align="end">end</Text>
        <Text variant="overline">love talking about</Text>
        <Text accessibilityRole="link">link</Text>
      </>,
    );
    expect(screen.getByText('muted')).toHaveStyle({ color: color.textMuted });
    expect(screen.getByText('danger')).toHaveStyle({ color: color.danger });
    expect(screen.getByText('violet')).toHaveStyle({ color: palette.violet });
    expect(screen.getByText('bold')).toHaveStyle({ fontFamily: 'Figtree_700Bold' });
    expect(screen.getByText('centre')).toHaveStyle({ textAlign: 'center' });
    expect(screen.getByText('end')).toHaveStyle({ textAlign: 'right' });
    expect(screen.getByText('love talking about')).toHaveStyle({
      textTransform: 'uppercase',
      letterSpacing: 1.6,
    });
    expect(screen.getByRole('link', { name: 'link' })).toBeOnTheScreen();
  });

  test('element children are passed through untouched', async () => {
    await render(
      <Text testID="outer">
        Hello <RNText>world</RNText>
      </Text>,
    );
    expect(screen.getByTestId('outer')).toHaveStyle({ fontFamily: 'Figtree_400Regular' });
    expect(screen.getByText('world')).toBeOnTheScreen();
  });
});

describe('BidiText', () => {
  test('isolates the text and aligns Arabic content to the right in the English UI', async () => {
    await render(<BidiText testID="t" text="كيف كان يومك؟" />);
    const node = screen.getByTestId('t');
    expect(node).toHaveTextContent(`${FSI}كيف كان يومك؟${PDI}`);
    expect(node).toHaveStyle({
      textAlign: 'right',
      writingDirection: 'rtl',
      fontFamily: 'IBMPlexSansArabic_400Regular',
    });
  });

  test('aligns English content to the left in the English UI', async () => {
    await render(<BidiText testID="t" text="Long, but good!" />);
    expect(screen.getByTestId('t')).toHaveStyle({ textAlign: 'left', writingDirection: 'ltr' });
  });

  test('in the Arabic layout, English content still sits on the physical left', async () => {
    setRTLLayout();
    await render(<BidiText testID="t" text="Dublin" />);
    // RN swaps left/right in RTL, so physical left is written as "right".
    expect(screen.getByTestId('t')).toHaveStyle({ textAlign: 'right', writingDirection: 'ltr' });
  });

  test('neutral-only text follows the layout direction', async () => {
    setRTLLayout();
    await render(<BidiText testID="t" text="22:00 – 8:00" />);
    expect(screen.getByTestId('t')).toHaveStyle({ writingDirection: 'rtl' });
  });
});
