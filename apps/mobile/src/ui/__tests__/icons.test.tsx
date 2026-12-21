import { color } from '@heloyu/design-tokens';
import { fireEvent, render, screen } from '@testing-library/react-native';

import { BubbleOption } from '../bubble-option';
import { CIRCLE_GROUP_RING_RADIUS, CIRCLE_GROUP_RINGS, CircleGroup } from '../circle-group-icon';
import { PARTNER_RING_RADIUS, PARTNER_RINGS, PartnerRings } from '../partner-icon';

describe('CircleGroup icon (V3 p. 6, mode "Circle")', () => {
  test('five rings on a pentagon, the first at the top, evenly spaced', () => {
    expect(CIRCLE_GROUP_RINGS).toHaveLength(5);
    const ring = (index: number) => {
      const found = CIRCLE_GROUP_RINGS[index % CIRCLE_GROUP_RINGS.length];
      if (!found) throw new Error(`no ring ${index}`);
      return found;
    };
    const top = ring(0);
    expect(top.cx).toBe(12);
    for (const other of CIRCLE_GROUP_RINGS.slice(1)) expect(other.cy).toBeGreaterThan(top.cy);
    // Equal distance between neighbours: a regular pentagon, not a random cluster.
    const sides = CIRCLE_GROUP_RINGS.map((current, index) => {
      const next = ring(index + 1);
      return Math.hypot(next.cx - current.cx, next.cy - current.cy);
    });
    const firstSide = sides[0] ?? Number.NaN;
    for (const side of sides) expect(side).toBeCloseTo(firstSide, 1);
    // Mirror-symmetric about the vertical axis, so it needs no flipping in Arabic.
    expect(ring(1).cx + ring(4).cx).toBeCloseTo(24, 1);
    expect(ring(2).cx + ring(3).cx).toBeCloseTo(24, 1);
  });

  test('every ring, stroke included, stays inside the 24 × 24 grid at the default stroke (no clipping)', () => {
    const extent = CIRCLE_GROUP_RING_RADIUS + 2 / 2;
    for (const { cx, cy } of CIRCLE_GROUP_RINGS) {
      expect(cx - extent).toBeGreaterThanOrEqual(0.5);
      expect(cx + extent).toBeLessThanOrEqual(23.5);
      expect(cy - extent).toBeGreaterThanOrEqual(0.5);
      expect(cy + extent).toBeLessThanOrEqual(23.5);
    }
  });

  test('takes the same size, colour and stroke props as the lucide icons', async () => {
    await render(<CircleGroup size={32} color={color.partner} strokeWidth={2.5} testID="circle-icon" />);
    const icon = screen.getByTestId('circle-icon');
    expect(icon).toHaveProp('width', 32);
    expect(icon).toHaveProp('height', 32);
    expect(icon).toHaveProp('stroke', color.partner);
    expect(icon).toHaveProp('strokeWidth', 2.5);
  });

  test('defaults: 24 dp, stroke 2, current colour', async () => {
    await render(<CircleGroup testID="circle-icon" />);
    const icon = screen.getByTestId('circle-icon');
    expect(icon).toHaveProp('width', 24);
    expect(icon).toHaveProp('strokeWidth', 2);
    expect(icon).toHaveProp('stroke', 'currentColor');
  });

  test('works as the "Circle" mode option: named by its label, selectable', async () => {
    const onPress = jest.fn();
    await render(
      <BubbleOption label="Circle" icon={CircleGroup} selected tone="partner" onPress={onPress} />,
    );
    const option = screen.getByRole('checkbox', { name: 'Circle' });
    expect(option).toBeChecked();
    await fireEvent.press(option);
    expect(onPress).toHaveBeenCalledTimes(1);
  });
});

describe('PartnerRings icon (V3 p. 6, mode "Partner")', () => {
  test('two rings that overlap, symmetric about the centre, inside the grid with their stroke', () => {
    const [left, right] = PARTNER_RINGS;
    const gap = right.cx - left.cx;
    expect(gap).toBeLessThan(2 * PARTNER_RING_RADIUS); // they overlap
    expect(gap).toBeGreaterThan(PARTNER_RING_RADIUS); // but stay two distinct people
    expect(left.cx + right.cx).toBeCloseTo(24); // mirror-symmetric: no flipping in Arabic
    const extent = PARTNER_RING_RADIUS + 1;
    expect(left.cx - extent).toBeGreaterThanOrEqual(0.5);
    expect(right.cx + extent).toBeLessThanOrEqual(23.5);
  });

  test('takes the lucide icon props and defaults', async () => {
    await render(<PartnerRings size={28} color={color.partner} testID="partner-icon" />);
    const icon = screen.getByTestId('partner-icon');
    expect(icon).toHaveProp('width', 28);
    expect(icon).toHaveProp('stroke', color.partner);
    expect(icon).toHaveProp('strokeWidth', 2);
  });
});
