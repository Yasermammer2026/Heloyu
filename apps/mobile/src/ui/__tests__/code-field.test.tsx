import { color } from '@heloyu/design-tokens';
import { fireEvent, render, screen } from '@testing-library/react-native';
import { useState } from 'react';

import { switchToArabic } from '@/test-support/rtl';

import { CodeField, type CodeFieldProps } from '../code-field';

function Controlled(props: Partial<CodeFieldProps>) {
  const [value, setValue] = useState(props.value ?? '');
  return <CodeField label="Code" testID="code" {...props} value={value} onChangeText={setValue} />;
}

test('one labelled input holds the code; each digit shows in its own cell', async () => {
  await render(<Controlled />);
  await fireEvent.changeText(screen.getByLabelText('Code'), '4821');
  expect(screen.getByTestId('code')).toHaveDisplayValue('4821');
  expect(screen.getByTestId('code-cell-0')).toHaveTextContent('4');
  expect(screen.getByTestId('code-cell-3')).toHaveTextContent('1');
  expect(screen.getByTestId('code-cell-4')).toHaveTextContent('');
  expect(screen.getByTestId('code-cell-5')).toBeOnTheScreen();
  expect(screen.queryByTestId('code-cell-6')).toBeNull();
});

test('the number of cells and the input length follow `length`', async () => {
  await render(<Controlled length={4} />);
  expect(screen.queryByTestId('code-cell-4')).toBeNull();
  expect(screen.getByTestId('code')).toHaveProp('maxLength', 4);
});

test('the cell waiting for the next digit is highlighted while focused', async () => {
  await render(<Controlled value="12" />);
  expect(screen.getByTestId('code-cell-2')).not.toHaveStyle({ borderColor: color.focus });
  await fireEvent(screen.getByTestId('code'), 'focus');
  expect(screen.getByTestId('code-cell-2')).toHaveStyle({ borderColor: color.focus });
  expect(screen.getByTestId('code-cell-1')).not.toHaveStyle({ borderColor: color.focus });
  await fireEvent(screen.getByTestId('code'), 'blur');
  expect(screen.getByTestId('code-cell-2')).not.toHaveStyle({ borderColor: color.focus });
});

test('an error marks every cell, is announced and becomes the hint', async () => {
  await render(<Controlled error="That code didn’t work." />);
  expect(screen.getByRole('alert')).toHaveTextContent('That code didn’t work.');
  expect(screen.getByTestId('code-cell-0')).toHaveStyle({ borderColor: color.danger });
  expect(screen.getByLabelText('Code')).toHaveProp('accessibilityHint', 'That code didn’t work.');
});

test('digits stay left to right in Arabic', async () => {
  await switchToArabic();
  await render(<Controlled />);
  expect(screen.getByTestId('code-field')).toHaveStyle({ direction: 'ltr', flexDirection: 'row' });
});

test('the input offers one-time-code autofill and a number pad', async () => {
  await render(<Controlled autoComplete="one-time-code" textContentType="oneTimeCode" />);
  const input = screen.getByTestId('code');
  expect(input).toHaveProp('keyboardType', 'number-pad');
  expect(input).toHaveProp('autoComplete', 'one-time-code');
});
