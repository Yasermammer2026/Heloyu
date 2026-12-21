import '@/test-support/router';

import { render, screen } from '@testing-library/react-native';
import { Dimensions, Keyboard, Text } from 'react-native';

import { AuthFrame } from '../components/auth-frame';

function frame() {
  return (
    <AuthFrame
      title="Check your email"
      lead="We sent a 6-digit code to"
      address="maestro.1797702069458.667782@example.com"
      art={<Text testID="art">art</Text>}
      footer={<Text testID="cta">Confirm</Text>}
      testID="frame">
      <Text>fields</Text>
    </AuthFrame>
  );
}

function windowHeight(height: number) {
  const metrics = { width: 360, height, scale: 2, fontScale: 1 };
  jest.spyOn(Dimensions, 'get').mockReturnValue(metrics);
}

test('the address sits on its own line, isolated, after the sentence that mentions it', async () => {
  await render(frame());
  expect(screen.getByText('We sent a 6-digit code to')).toBeOnTheScreen();
  expect(screen.getByTestId('frame-address')).toHaveTextContent(
    /maestro\.1797702069458\.667782@example\.com/,
  );
  expect(screen.getByTestId('art')).toBeOnTheScreen();
});

test('tall screens keep the main action pinned, even with the keyboard open', async () => {
  windowHeight(860);
  jest.spyOn(Keyboard, 'isVisible').mockReturnValue(true);
  await render(frame());
  expect(screen.getByTestId('cta')).toBeOnTheScreen();
  expect(screen.queryByTestId('auth-inline-footer')).toBeNull();
});

test('short screens with the keyboard open move the action into the form and hide the art', async () => {
  windowHeight(640);
  jest.spyOn(Keyboard, 'isVisible').mockReturnValue(true);
  await render(frame());
  expect(screen.getByTestId('auth-inline-footer')).toHaveTextContent('Confirm');
  expect(screen.getAllByTestId('cta')).toHaveLength(1);
  expect(screen.queryByTestId('art')).toBeNull();
});

test('short screens without the keyboard keep the action pinned but leave the art out', async () => {
  // Regression (small-screen pass, 2026-12-21): at 640 dp the illustration pushed sign-in's second error
  // under the pinned button. The art is decoration; the form needs the room.
  windowHeight(640);
  jest.spyOn(Keyboard, 'isVisible').mockReturnValue(false);
  await render(frame());
  expect(screen.queryByTestId('auth-inline-footer')).toBeNull();
  expect(screen.getByTestId('cta')).toBeOnTheScreen();
  expect(screen.queryByTestId('art')).toBeNull();
});

test('tall screens without the keyboard show the art', async () => {
  windowHeight(860);
  jest.spyOn(Keyboard, 'isVisible').mockReturnValue(false);
  await render(frame());
  expect(screen.getByTestId('art')).toBeOnTheScreen();
});
