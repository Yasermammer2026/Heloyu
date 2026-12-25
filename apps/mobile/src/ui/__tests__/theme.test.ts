import { I18nManager } from 'react-native';

import { setRTLLayout } from '@/test-support/rtl';

import { alignForDirection, isRTL, mirrorStyle } from '../direction';
import { bubbleCorners, fontFamily, hitSlopFor, lineHeight } from '../theme';

test('fontFamily picks the face by weight and script', () => {
  expect(fontFamily(400, 'latin')).toBe('Figtree_400Regular');
  expect(fontFamily(800, 'latin')).toBe('Figtree_800ExtraBold');
  expect(fontFamily(500, 'arabic')).toBe('IBMPlexSansArabic_500Medium');
  expect(fontFamily(800, 'arabic')).toBe('IBMPlexSansArabic_700Bold');
});

test('Latin headings at 800 use Bricolage Grotesque; other text and Arabic headings do not', () => {
  for (const variant of ['display', 'title', 'headline'] as const) {
    expect(fontFamily(800, 'latin', variant)).toBe('BricolageGrotesque_800ExtraBold');
    expect(fontFamily(800, 'arabic', variant)).toBe('IBMPlexSansArabic_700Bold');
  }
  expect(fontFamily(700, 'latin', 'title')).toBe('Figtree_700Bold'); // a lighter heading weight stays Figtree
  expect(fontFamily(700, 'latin', 'label')).toBe('Figtree_700Bold');
  expect(fontFamily(800, 'latin', 'bodyStrong')).toBe('Figtree_800ExtraBold');
});

test('Arabic lines are taller than Latin lines at the same size', () => {
  expect(lineHeight('body', 'latin')).toBe(24);
  expect(lineHeight('body', 'arabic')).toBe(30);
  expect(lineHeight('display', 'arabic')).toBeGreaterThan(lineHeight('display', 'latin'));
  expect(lineHeight('display', 'arabic')).toBeGreaterThan(50);
});

test('bubble corners: one tight tail corner, logical so it mirrors in Arabic', () => {
  expect(bubbleCorners('bottomStart', 20)).toEqual({
    borderTopStartRadius: 20,
    borderTopEndRadius: 20,
    borderBottomStartRadius: 6,
    borderBottomEndRadius: 20,
  });
  expect(bubbleCorners('bottomEnd', 20)).toMatchObject({
    borderBottomStartRadius: 20,
    borderBottomEndRadius: 6,
  });
  expect(Object.values(bubbleCorners('none', 20))).toEqual([20, 20, 20, 20]);
  expect(bubbleCorners().borderTopStartRadius).toBe(22);
});

test('hitSlopFor grows small controls to 48 dp and leaves large ones alone', () => {
  expect(hitSlopFor(52, 32)).toEqual({ top: 8, bottom: 8, left: 0, right: 0 });
  expect(hitSlopFor(41, 39)).toEqual({ top: 5, bottom: 5, left: 4, right: 4 });
  expect(hitSlopFor(64, 64)).toEqual({ top: 0, bottom: 0, left: 0, right: 0 });
});

describe('direction helpers', () => {
  test('left-to-right layout', () => {
    expect(isRTL()).toBe(false);
    expect(alignForDirection('ltr')).toBe('left');
    expect(alignForDirection('rtl')).toBe('right');
    expect(mirrorStyle()).toBeUndefined();
  });

  test('right-to-left layout swaps the textAlign value and mirrors icons', () => {
    setRTLLayout();
    expect(isRTL()).toBe(true);
    // React Native swaps left/right in RTL, so physical right is written as "left".
    expect(alignForDirection('rtl')).toBe('left');
    expect(alignForDirection('ltr')).toBe('right');
    expect(mirrorStyle()).toEqual({ transform: [{ scaleX: -1 }] });
  });

  test('right-to-left layout with swapping turned off uses physical values', () => {
    setRTLLayout(false);
    expect(I18nManager.doLeftAndRightSwapInRTL).toBe(false);
    expect(alignForDirection('rtl')).toBe('right');
    expect(alignForDirection('ltr')).toBe('left');
  });
});
