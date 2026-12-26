import { typography } from '@heloyu/design-tokens';
import { act, renderHook } from '@testing-library/react-native';
import { useFonts } from 'expo-font';
import { AccessibilityInfo } from 'react-native';

import { appFonts, useAppFonts } from '../fonts';
import { useReducedMotion } from '../use-reduced-motion';

jest.mock('expo-font', () => ({ useFonts: jest.fn() }));

test('the app loads exactly the font faces the tokens name', () => {
  const tokenFaces = new Set([
    ...Object.values(typography.families.latin),
    ...Object.values(typography.families.arabic),
    ...Object.values(typography.families.display),
  ]);
  expect(new Set(Object.keys(appFonts))).toEqual(tokenFaces);
});

test.each([
  [[true, null], true],
  [[false, null], false],
  [[false, new Error('font file missing')], true], // falls back to the system font instead of blocking
] as const)('useAppFonts with useFonts → %p is ready: %p', async (result, ready) => {
  jest.mocked(useFonts).mockReturnValue(result as unknown as ReturnType<typeof useFonts>);
  const { result: hook } = await renderHook(() => useAppFonts());
  expect(hook.current).toBe(ready);
});

test('useReducedMotion follows the OS setting and its changes, and unsubscribes', async () => {
  const remove = jest.fn();
  let listener: ((value: boolean) => void) | undefined;
  jest.spyOn(AccessibilityInfo, 'isReduceMotionEnabled').mockResolvedValue(true);
  jest.spyOn(AccessibilityInfo, 'addEventListener').mockImplementation((_event, handler) => {
    listener = handler as (value: boolean) => void;
    return { remove } as unknown as ReturnType<typeof AccessibilityInfo.addEventListener>;
  });
  const { result, unmount } = await renderHook(() => useReducedMotion());
  await act(async () => {});
  expect(result.current).toBe(true);
  await act(async () => listener?.(false));
  expect(result.current).toBe(false);
  await unmount();
  expect(remove).toHaveBeenCalled();
});

test('useReducedMotion ignores a late answer after unmount', async () => {
  let resolve: (value: boolean) => void = () => {};
  jest.spyOn(AccessibilityInfo, 'isReduceMotionEnabled').mockReturnValue(new Promise((r) => (resolve = r)));
  const { result, unmount } = await renderHook(() => useReducedMotion());
  await unmount();
  await act(async () => resolve(true));
  expect(result.current).toBe(false);
});
