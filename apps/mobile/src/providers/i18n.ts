import './intl';

import {
  getDirection,
  initI18n,
  isSupportedLanguage,
  resolveLanguage,
  type Language,
} from '@heloyu/localization';
import { reloadAppAsync } from 'expo';
import { getLocales } from 'expo-localization';
import Storage from 'expo-sqlite/kv-store';
import { createInstance } from 'i18next';
import { initReactI18next } from 'react-i18next';
import { I18nManager } from 'react-native';

const LANGUAGE_KEY = 'heloyu.language';

/** User's explicit choice if any, otherwise the first supported device language. */
function initialLanguage(): Language {
  const stored = Storage.getItemSync(LANGUAGE_KEY);
  if (stored && isSupportedLanguage(stored)) return stored;
  return resolveLanguage(getLocales().map((locale) => locale.languageTag));
}

export const i18n = initI18n(createInstance().use(initReactI18next), initialLanguage());

/**
 * Keeps native layout direction in step with the language. Arabic mirrors the whole app (Design V3).
 * React Native applies a direction change only after a reload.
 */
export function syncLayoutDirection(language: string): boolean {
  const rtl = getDirection(language) === 'rtl';
  if (I18nManager.isRTL === rtl) return false;
  I18nManager.allowRTL(rtl);
  I18nManager.forceRTL(rtl);
  return true;
}

export async function setLanguage(language: Language): Promise<void> {
  Storage.setItemSync(LANGUAGE_KEY, language);
  await i18n.changeLanguage(language);
  if (syncLayoutDirection(language)) await reloadAppAsync('Layout direction changed');
}
