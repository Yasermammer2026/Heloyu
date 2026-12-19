import { I18nManager } from 'react-native';

import { i18n } from '@/providers/i18n';

// Test files that use these helpers start every test in English again.
afterEach(async () => {
  if (i18n.language !== 'en') await i18n.changeLanguage('en');
});

/**
 * Lays the app out right-to-left for the rest of the test, as Arabic does on a device. Restored by
 * `jest.restoreAllMocks()` (configured in jest.setup.ts).
 */
export function setRTLLayout(swapLeftAndRight = true): void {
  jest.replaceProperty(I18nManager, 'isRTL', true);
  jest.replaceProperty(I18nManager, 'doLeftAndRightSwapInRTL', swapLeftAndRight);
}

/** Arabic UI strings and RTL layout together, as after switching the app language to Arabic. */
export async function switchToArabic(): Promise<void> {
  setRTLLayout();
  await i18n.changeLanguage('ar');
}
