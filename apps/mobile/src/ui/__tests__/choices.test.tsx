import { color, palette } from '@heloyu/design-tokens';
import { act, fireEvent, render, screen, within } from '@testing-library/react-native';
import { GraduationCap, Mic } from '../icons';
import { useState } from 'react';
import { AccessibilityInfo } from 'react-native';

import { setRTLLayout } from '@/test-support/rtl';

import { BubbleOption } from '../bubble-option';
import { Checkbox } from '../checkbox';
import { Chip, ChipGroup } from '../chip';
import { Segmented } from '../segmented';
import { Toggle } from '../toggle';

const interests = [
  { value: 'food', label: 'Food', tone: 'you' },
  { value: 'family', label: 'Family', tone: 'sun' },
  { value: 'books', label: 'Books', tone: 'sky' },
] as const;

describe('Chip', () => {
  test('unselected chips are white with an outline; selected take their tone', async () => {
    await render(
      <>
        <Chip label="Music" selected={false} />
        <Chip label="Food" selected tone="you" />
      </>,
    );
    expect(screen.getByRole('checkbox', { name: 'Music' })).toHaveStyle({
      backgroundColor: palette.white,
      borderColor: color.controlBorder,
    });
    expect(screen.getByRole('checkbox', { name: 'Food' })).toHaveStyle({
      backgroundColor: palette.tangerine,
    });
    expect(screen.getByRole('checkbox', { name: 'Food' })).toBeChecked();
    expect(screen.getByText('Food')).toHaveStyle({ color: palette.ink });
  });

  test('40 dp chips reach the 48 dp touch target through hit slop', async () => {
    await render(<Chip label="Music" selected={false} />);
    const chip = screen.getByRole('checkbox', { name: 'Music' });
    expect(chip).toHaveStyle({ minHeight: 40 });
    expect(chip.props.hitSlop.top + chip.props.hitSlop.bottom + 40).toBeGreaterThanOrEqual(48);
  });

  test('a selected pill shows a check, so the state does not rely on colour alone', async () => {
    await render(
      <>
        <Chip label="Food" selected testID="food" />
        <Chip label="Film" selected={false} testID="film" />
        <Chip label="Campus" selected icon={GraduationCap} testID="campus" />
      </>,
    );
    expect(within(screen.getByTestId('food')).getByTestId('chip-check')).toBeOnTheScreen();
    expect(within(screen.getByTestId('film')).queryByTestId('chip-check')).toBeNull();
    // A chip with its own icon keeps the icon instead.
    expect(within(screen.getByTestId('campus')).queryByTestId('chip-check')).toBeNull();
  });

  test('bubble chips are 48 dp with a speech-bubble tail and an icon', async () => {
    await render(
      <Chip label="Campus" selected tone="ink" shape="bubble" icon={GraduationCap} role="radio" />,
    );
    const chip = screen.getByRole('radio', { name: 'Campus' });
    expect(chip).toHaveStyle({ minHeight: 48, backgroundColor: palette.ink, borderBottomStartRadius: 6 });
  });

  test('disabled chips do not respond', async () => {
    const onPress = jest.fn();
    await render(<Chip label="Music" selected={false} disabled onPress={onPress} />);
    await fireEvent.press(screen.getByRole('checkbox', { name: 'Music' }));
    expect(onPress).not.toHaveBeenCalled();
    expect(screen.getByRole('checkbox', { name: 'Music' })).toBeDisabled();
  });
});

describe('ChipGroup', () => {
  test('multi-select adds and removes values and shows its label', async () => {
    const onChange = jest.fn();
    await render(
      <ChipGroup
        multiple
        label="Love talking about"
        options={interests}
        value={['food']}
        onChange={onChange}
        testID="g"
      />,
    );
    expect(screen.getByTestId('g-options')).not.toHaveProp('accessibilityRole', 'radiogroup');
    expect(screen.getByText('Love talking about')).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('checkbox', { name: 'Books' }));
    expect(onChange).toHaveBeenLastCalledWith(['food', 'books']);
    await fireEvent.press(screen.getByRole('checkbox', { name: 'Food' }));
    expect(onChange).toHaveBeenLastCalledWith([]);
    expect(screen.getByTestId('g-family')).not.toBeChecked();
  });

  test('single-select is a radio group that reports the chosen value', async () => {
    function Scope() {
      const [value, setValue] = useState<'campus' | 'country' | 'world' | null>(null);
      return (
        <ChipGroup
          label="Look first"
          options={[
            { value: 'campus', label: 'Campus', tone: 'ink' },
            { value: 'country', label: 'Country', tone: 'ink' },
            { value: 'world', label: 'World', tone: 'ink' },
          ]}
          value={value}
          onChange={setValue}
          testID="scope"
        />
      );
    }
    await render(<Scope />);
    // The group is not itself focusable (that would merge its radios into one stop); it carries the role.
    expect(screen.getByTestId('scope-options')).toHaveProp('accessibilityRole', 'radiogroup');
    expect(screen.getByTestId('scope-options')).toHaveProp('accessibilityLabel', 'Look first');
    expect(screen.getAllByRole('radio').filter((r) => r.props.accessibilityState.checked)).toHaveLength(0);
    await fireEvent.press(screen.getByRole('radio', { name: 'World' }));
    expect(screen.getByRole('radio', { name: 'World' })).toBeChecked();
    await fireEvent.press(screen.getByRole('radio', { name: 'Campus' }));
    expect(screen.getByRole('radio', { name: 'Campus' })).toBeChecked();
    expect(screen.getByRole('radio', { name: 'World' })).not.toBeChecked();
  });

  test('a disabled group ignores presses', async () => {
    const onChange = jest.fn();
    await render(<ChipGroup options={interests} value={null} onChange={onChange} disabled />);
    await fireEvent.press(screen.getByRole('radio', { name: 'Food' }));
    expect(onChange).not.toHaveBeenCalled();
  });
});

describe('BubbleOption', () => {
  test('a 64 dp bubble with its label; selected takes the tone', async () => {
    const onPress = jest.fn();
    await render(
      <>
        <BubbleOption label="Voice" icon={Mic} selected tone="partner" onPress={onPress} />
        <BubbleOption label="Video" icon={Mic} selected={false} disabled />
      </>,
    );
    const voice = screen.getByRole('checkbox', { name: 'Voice' });
    expect(voice).toBeChecked();
    await fireEvent.press(voice);
    expect(onPress).toHaveBeenCalled();
    expect(screen.getByRole('checkbox', { name: 'Video' })).toBeDisabled();
    expect(screen.getByText('Voice')).toBeOnTheScreen();
  });
});

describe('Segmented', () => {
  const options = [
    { value: 'anyone', label: 'Anyone' },
    { value: 'women', label: 'Women' },
    { value: 'men', label: 'Men' },
  ] as const;

  test('radio group with one checked segment; pressing reports the value', async () => {
    const onChange = jest.fn();
    await render(
      <Segmented label="Comfortable with" options={options} value="anyone" onChange={onChange} testID="s" />,
    );
    expect(screen.getByTestId('s-track')).toHaveProp('accessibilityRole', 'radiogroup');
    expect(screen.getByTestId('s-track')).toHaveProp('accessibilityLabel', 'Comfortable with');
    expect(screen.getByRole('radio', { name: 'Anyone' })).toBeChecked();
    expect(screen.getByRole('radio', { name: 'Anyone' })).toHaveStyle({
      backgroundColor: palette.white,
      minHeight: 48,
    });
    await fireEvent.press(screen.getByTestId('s-men'));
    expect(onChange).toHaveBeenCalledWith('men');
  });

  test('disabled segments ignore presses', async () => {
    const onChange = jest.fn();
    await render(<Segmented options={options} value="anyone" onChange={onChange} disabled />);
    await fireEvent.press(screen.getByRole('radio', { name: 'Women' }));
    expect(onChange).not.toHaveBeenCalled();
  });
});

describe('Toggle', () => {
  test('a named switch: accessible tangerine on, pebble off, flips on press', async () => {
    function Spark() {
      const [on, setOn] = useState(false);
      return <Toggle accessibilityLabel="Spark in my chats" value={on} onValueChange={setOn} />;
    }
    await render(<Spark />);
    const toggle = screen.getByRole('switch', { name: 'Spark in my chats' });
    expect(toggle).not.toBeChecked();
    expect(toggle).toHaveStyle({ backgroundColor: color.switchOff });
    await fireEvent.press(toggle);
    expect(toggle).toBeChecked();
    // The on track uses the 3:1 interactive variant, not the brand fill (2.85:1 on white).
    expect(toggle).toHaveStyle({ backgroundColor: color.interactive });
  });

  test('the 32 dp track reaches 48 dp through hit slop; disabled ignores presses', async () => {
    const onValueChange = jest.fn();
    await render(<Toggle accessibilityLabel="Quiet hours" value onValueChange={onValueChange} disabled />);
    const toggle = screen.getByRole('switch', { name: 'Quiet hours' });
    expect(toggle.props.hitSlop.top + toggle.props.hitSlop.bottom + 32).toBeGreaterThanOrEqual(48);
    await fireEvent.press(toggle);
    expect(onValueChange).not.toHaveBeenCalled();
    expect(toggle).toBeDisabled();
  });

  test('works in the Arabic layout and with reduced motion', async () => {
    setRTLLayout();
    jest.spyOn(AccessibilityInfo, 'isReduceMotionEnabled').mockResolvedValue(true);
    const onValueChange = jest.fn();
    await render(<Toggle accessibilityLabel="Larger text" value={false} onValueChange={onValueChange} />);
    await act(async () => {});
    await fireEvent.press(screen.getByRole('switch', { name: 'Larger text' }));
    expect(onValueChange).toHaveBeenCalledWith(true);
  });
});

describe('Checkbox', () => {
  test('the whole row toggles the box and reports the new state', async () => {
    const onChange = jest.fn();
    await render(<Checkbox label="I’m 18 or older" checked={false} onChange={onChange} />);
    const box = screen.getByRole('checkbox', { name: 'I’m 18 or older' });
    expect(box).not.toBeChecked();
    expect(box).toHaveStyle({ minHeight: 48 });
    await fireEvent.press(box);
    expect(onChange).toHaveBeenCalledWith(true);
  });

  test('checked state and a required-confirmation error', async () => {
    const { rerender } = await render(
      <Checkbox label="I’m 18 or older" checked={false} onChange={jest.fn()} error="Required" />,
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Required');
    await rerender(<Checkbox label="I’m 18 or older" checked onChange={jest.fn()} />);
    expect(screen.getByRole('checkbox', { name: 'I’m 18 or older' })).toBeChecked();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  test('disabled checkboxes ignore presses', async () => {
    const onChange = jest.fn();
    await render(<Checkbox label="I’m 18 or older" checked={false} onChange={onChange} disabled />);
    await fireEvent.press(screen.getByRole('checkbox', { name: 'I’m 18 or older' }));
    expect(onChange).not.toHaveBeenCalled();
  });
});
