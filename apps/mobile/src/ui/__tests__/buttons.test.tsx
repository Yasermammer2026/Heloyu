import { color, palette } from '@heloyu/design-tokens';
import { fireEvent, render, screen } from '@testing-library/react-native';
import { Search, X } from '../icons';

import { setRTLLayout } from '@/test-support/rtl';

import { Button } from '../button';
import { IconButton } from '../icon-button';

describe('Button', () => {
  test('disabled keeps its shape on sand with readable text, and is announced as disabled', async () => {
    const onPress = jest.fn();
    await render(
      <>
        <Button label="Send code" disabled onPress={onPress} />
        <Button label="Resend" variant="ghost" disabled />
      </>,
    );
    const button = screen.getByRole('button', { name: 'Send code' });
    expect(button).toBeDisabled();
    expect(button).toHaveStyle({ backgroundColor: color.disabledSurface });
    expect(button).not.toHaveStyle({ opacity: 0.4 });
    expect(screen.getByText('Send code')).toHaveStyle({ color: color.disabledText });
    expect(screen.getByText('Resend')).toHaveStyle({ color: color.disabledText });
    await fireEvent.press(button);
    expect(onPress).not.toHaveBeenCalled();
  });

  test('press feedback scales the button and passes press-in/out to the caller', async () => {
    const onPressIn = jest.fn();
    const onPressOut = jest.fn();
    await render(<Button label="Next" onPressIn={onPressIn} onPressOut={onPressOut} />);
    const button = screen.getByRole('button', { name: 'Next' });
    expect(button).toHaveStyle({ transform: [{ scale: 1 }] });
    await fireEvent(button, 'pressIn');
    await fireEvent(button, 'pressOut');
    expect(onPressIn).toHaveBeenCalledTimes(1);
    expect(onPressOut).toHaveBeenCalledTimes(1);
  });

  test('is a named button that calls onPress', async () => {
    const onPress = jest.fn();
    await render(<Button label="Meet someone" variant="you" onPress={onPress} />);
    const button = screen.getByRole('button', { name: 'Meet someone' });
    await fireEvent.press(button);
    expect(onPress).toHaveBeenCalledTimes(1);
    expect(button).toBeEnabled();
    expect(button).not.toBeBusy();
  });

  test('V3 colours: ink text on tangerine, paper text on ink, underlined ghost', async () => {
    await render(
      <>
        <Button label="you" variant="you" />
        <Button label="primary" />
        <Button label="ghost" variant="ghost" />
        <Button label="danger" variant="danger" />
      </>,
    );
    expect(screen.getByRole('button', { name: 'you' })).toHaveStyle({ backgroundColor: color.you });
    expect(screen.getByText('you')).toHaveStyle({ color: palette.ink });
    expect(screen.getByRole('button', { name: 'primary' })).toHaveStyle({ backgroundColor: palette.ink });
    expect(screen.getByText('primary')).toHaveStyle({ color: palette.paper });
    expect(screen.getByText('ghost')).toHaveStyle({ textDecorationLine: 'underline' });
    expect(screen.getByText('danger')).toHaveStyle({ color: palette.white });
  });

  test('meets the 48 dp touch target; large is 56 dp', async () => {
    await render(
      <>
        <Button label="md" />
        <Button label="lg" size="lg" fullWidth />
      </>,
    );
    expect(screen.getByRole('button', { name: 'md' })).toHaveStyle({ minHeight: 48 });
    expect(screen.getByRole('button', { name: 'lg' })).toHaveStyle({ minHeight: 56, alignSelf: 'stretch' });
  });

  test('disabled buttons do not respond and say so', async () => {
    const onPress = jest.fn();
    await render(<Button label="Next" disabled onPress={onPress} />);
    const button = screen.getByRole('button', { name: 'Next' });
    await fireEvent.press(button);
    expect(onPress).not.toHaveBeenCalled();
    expect(button).toBeDisabled();
  });

  test('loading shows a spinner, is busy and ignores presses', async () => {
    const onPress = jest.fn();
    await render(<Button label="Saving" loading chevron onPress={onPress} />);
    const button = screen.getByRole('button', { name: 'Saving' });
    expect(button).toBeBusy();
    expect(button).toBeDisabled();
    expect(screen.getByTestId('button-spinner')).toBeOnTheScreen();
    await fireEvent.press(button);
    expect(onPress).not.toHaveBeenCalled();
  });

  test('the chevron points forward in English', async () => {
    await render(<Button label="Next" chevron />);
    expect(screen.getByTestId('button-chevron')).not.toHaveStyle({ transform: [{ scaleX: -1 }] });
  });

  test('icon and chevron; the chevron mirrors in Arabic', async () => {
    setRTLLayout();
    await render(<Button label="That’s me" icon={Search} chevron />);
    expect(screen.getByTestId('button-chevron')).toHaveStyle({ transform: [{ scaleX: -1 }] });
  });
});

describe('IconButton', () => {
  test('is a 48 dp named button', async () => {
    const onPress = jest.fn();
    await render(<IconButton icon={X} accessibilityLabel="Close" onPress={onPress} />);
    const button = screen.getByRole('button', { name: 'Close' });
    expect(button).toHaveStyle({ width: 48, height: 48 });
    await fireEvent.press(button);
    expect(onPress).toHaveBeenCalled();
  });

  test('tones draw an icon bubble; disabled does not respond', async () => {
    const onPress = jest.fn();
    await render(<IconButton icon={X} tone="ai" accessibilityLabel="Spark" disabled onPress={onPress} />);
    const button = screen.getByRole('button', { name: 'Spark' });
    expect(button).toHaveStyle({ backgroundColor: palette.lilac, borderBottomStartRadius: 6 });
    expect(button).toBeDisabled();
    await fireEvent.press(button);
    expect(onPress).not.toHaveBeenCalled();
  });

  test('mirrored icons flip only in the Arabic layout', async () => {
    await render(<IconButton icon={X} mirrored accessibilityLabel="Back" />);
    expect(screen.getByTestId('icon-button-icon')).not.toHaveStyle({ transform: [{ scaleX: -1 }] });
    await screen.unmount();
    setRTLLayout();
    await render(<IconButton icon={X} mirrored accessibilityLabel="Back" />);
    expect(screen.getByTestId('icon-button-icon')).toHaveStyle({ transform: [{ scaleX: -1 }] });
  });
});
