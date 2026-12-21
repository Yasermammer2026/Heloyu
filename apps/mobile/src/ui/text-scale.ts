import { create } from 'zustand';

/** "Larger text" (V3 p. 27): Heloyu's own step up, on top of the system font size, which always applies. */
export const LARGER_TEXT_SCALE = 1.15;

type TextScaleState = { scale: number; setLarger: (larger: boolean) => void };

export const useTextScale = create<TextScaleState>((set) => ({
  scale: 1,
  setLarger: (larger) => set({ scale: larger ? LARGER_TEXT_SCALE : 1 }),
}));
