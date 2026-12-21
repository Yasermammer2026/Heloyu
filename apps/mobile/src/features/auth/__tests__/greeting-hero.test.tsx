import { act, fireEvent, render, screen } from '@testing-library/react-native';
import { AccessibilityInfo } from 'react-native';

import '@/providers/i18n';

import { GreetingHero } from '../components/greeting-hero';

test('one image label for screen readers; the bubbles themselves are hidden from them', async () => {
  await render(<GreetingHero />);
  expect(screen.getByRole('image', { name: /hello/i })).toBeOnTheScreen();
  expect(screen.getByTestId('welcome-bubble-0', { includeHiddenElements: true })).toHaveProp(
    'importantForAccessibility',
    'no-hide-descendants',
  );
});

test('under "reduce motion" every bubble is simply there: fully visible, not moving in', async () => {
  jest.spyOn(AccessibilityInfo, 'isReduceMotionEnabled').mockResolvedValue(true);
  const view = await render(<GreetingHero />);
  await act(async () => {});
  // The OS setting arrives asynchronously; the next render shows the bubbles at rest.
  await view.rerender(<GreetingHero />);
  for (let index = 0; index < 6; index++) {
    expect(screen.getByTestId(`welcome-bubble-${index}`, { includeHiddenElements: true })).toHaveStyle({
      opacity: 1,
    });
  }
});

test('bubbles keep their composed size on tall screens and scale down on short ones', async () => {
  await render(<GreetingHero />);
  const bubble = () => screen.getByTestId('welcome-bubble-1', { includeHiddenElements: true });
  expect(bubble()).toHaveStyle({ transform: [{ scale: 1 }, { translateY: expect.anything() }] });
  await fireEvent(screen.getByTestId('welcome-hero'), 'layout', {
    nativeEvent: { layout: { x: 0, y: 0, width: 360, height: 252 } },
  });
  expect(bubble()).toHaveStyle({ transform: [{ scale: 0.6 }, { translateY: expect.anything() }] });
});
