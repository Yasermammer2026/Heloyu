import { color } from '@heloyu/design-tokens';
import { fireEvent, render, screen } from '@testing-library/react-native';
import { Search } from '../icons';
import { useState } from 'react';

import { switchToArabic } from '@/test-support/rtl';

import { TextField, type TextFieldProps } from '../text-field';

function Controlled(props: Partial<TextFieldProps>) {
  const [value, setValue] = useState(props.value ?? '');
  return <TextField label="What should people call you?" {...props} value={value} onChangeText={setValue} />;
}

test('the visible label names the input and typing updates the value', async () => {
  await render(<Controlled testID="name" />);
  const input = screen.getByLabelText('What should people call you?');
  await fireEvent.changeText(input, 'Lina');
  expect(screen.getByTestId('name')).toHaveDisplayValue('Lina');
  expect(screen.getByText('What should people call you?')).toBeOnTheScreen();
});

test('helper text is shown and given as the accessibility hint', async () => {
  await render(<Controlled helper="Shown to people you meet" />);
  expect(screen.getByText('Shown to people you meet')).toBeOnTheScreen();
  expect(screen.getByLabelText('What should people call you?')).toHaveProp(
    'accessibilityHint',
    'Shown to people you meet',
  );
});

test('an error replaces the helper, is announced as an alert and marks the field', async () => {
  await render(<Controlled helper="Shown to people you meet" error="Please enter a name" testID="name" />);
  expect(screen.getByTestId('name-field')).toHaveStyle({ borderColor: color.danger });
  expect(screen.queryByText('Shown to people you meet')).toBeNull();
  expect(screen.getByRole('alert')).toHaveTextContent('Please enter a name');
  expect(screen.getByLabelText('What should people call you?')).toHaveProp(
    'accessibilityHint',
    'Please enter a name',
  );
});

test('optional fields say so visually and to screen readers', async () => {
  await render(<Controlled optional />);
  expect(screen.getByText('  Optional')).toBeOnTheScreen();
  expect(screen.getByLabelText('What should people call you?, Optional')).toBeOnTheScreen();
});

test('character counter follows the value and announces a sentence', async () => {
  await render(<Controlled maxLength={60} value="Galway" />);
  expect(screen.getByText('6/60')).toBeOnTheScreen();
  expect(screen.getByLabelText('6 of 60 characters')).toBeOnTheScreen();
});

test('fixed-length fields can hide the counter', async () => {
  await render(<Controlled maxLength={6} value="123" showCount={false} />);
  expect(screen.queryByText('3/6')).toBeNull();
});

test('Arabic typed in the English UI is shaped in the Arabic face and aligned right', async () => {
  await render(<Controlled testID="name" />);
  await fireEvent.changeText(screen.getByTestId('name'), 'لينا');
  expect(screen.getByTestId('name')).toHaveStyle({
    fontFamily: 'IBMPlexSansArabic_400Regular',
    textAlign: 'right',
    writingDirection: 'rtl',
  });
});

test('Latin typed in the Arabic UI stays left-to-right on the physical left', async () => {
  await switchToArabic();
  await render(<Controlled testID="name" label="بماذا يناديك الناس؟" optional />);
  await fireEvent.changeText(screen.getByTestId('name'), 'Lina');
  expect(screen.getByTestId('name')).toHaveStyle({
    fontFamily: 'Figtree_400Regular',
    writingDirection: 'ltr',
    textAlign: 'right',
  });
  expect(screen.getByLabelText('بماذا يناديك الناس؟, اختياري')).toBeOnTheScreen();
});

test('focus and blur change the outline and reach the caller', async () => {
  const onFocus = jest.fn();
  const onBlur = jest.fn();
  await render(<Controlled testID="name" icon={Search} onFocus={onFocus} onBlur={onBlur} />);
  const input = screen.getByTestId('name');
  await fireEvent(input, 'focus');
  expect(onFocus).toHaveBeenCalled();
  expect(screen.getByTestId('name-field')).toHaveStyle({ borderColor: color.focus, borderWidth: 2 });
  await fireEvent(input, 'blur');
  expect(onBlur).toHaveBeenCalled();
  expect(screen.getByTestId('name-field')).toHaveStyle({ borderColor: color.controlBorder });
});

test('read-only fields are marked disabled; multiline fields are taller', async () => {
  await render(<Controlled testID="name" editable={false} multiline />);
  const input = screen.getByTestId('name');
  expect(input).toBeDisabled();
  expect(screen.getByTestId('name-field')).toHaveStyle({ minHeight: 96, opacity: 0.5 });
});

test('a hidden label is still the field’s accessible name', async () => {
  await render(<TextField label="Search languages" hideLabel placeholder="Any language, any script" />);
  expect(screen.queryByText('Search languages')).toBeNull();
  expect(screen.getByLabelText('Search languages')).toBeOnTheScreen();
});
