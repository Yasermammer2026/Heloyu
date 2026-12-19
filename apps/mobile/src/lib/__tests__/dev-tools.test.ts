import { devToolsEnabled } from '../dev-tools';

const globals = globalThis as unknown as { __DEV__: boolean };

test('dev tools follow __DEV__', () => {
  const original = globals.__DEV__;
  try {
    globals.__DEV__ = true;
    expect(devToolsEnabled()).toBe(true);
    globals.__DEV__ = false;
    expect(devToolsEnabled()).toBe(false);
  } finally {
    globals.__DEV__ = original;
  }
});
