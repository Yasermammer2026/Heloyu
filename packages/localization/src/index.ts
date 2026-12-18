import type { i18n as I18n } from 'i18next';

import { ar, en } from './resources.ts';

export { ar, en };

export const supportedLanguages = ['en', 'ar'] as const;
export type Language = (typeof supportedLanguages)[number];
export type Direction = 'ltr' | 'rtl';

export const defaultLanguage: Language = 'en';
export const defaultNamespace = 'common';

const rtlLanguages: ReadonlySet<string> = new Set(['ar']);

export const resources = {
  en: { common: en.common },
  ar: { common: ar.common },
} as const;

export function isSupportedLanguage(value: string): value is Language {
  return (supportedLanguages as readonly string[]).includes(value);
}

/** Text and layout direction for a language. Arabic mirrors the whole app (Design V3). */
export function getDirection(language: string): Direction {
  return rtlLanguages.has(baseLanguage(language)) ? 'rtl' : 'ltr';
}

/** First supported language from a preference list such as ['ar-EG', 'en-IE']. */
export function resolveLanguage(preferred: readonly string[]): Language {
  for (const tag of preferred) {
    const base = baseLanguage(tag);
    if (isSupportedLanguage(base)) return base;
  }
  return defaultLanguage;
}

/**
 * Initialises an app-owned i18next instance with the bundled resources.
 * Synchronous (`initAsync: false`), so the first render already has translations.
 */
export function initI18n(instance: I18n, language: Language): I18n {
  void instance.init({
    resources,
    lng: language,
    fallbackLng: defaultLanguage,
    defaultNS: defaultNamespace,
    ns: [defaultNamespace],
    interpolation: { escapeValue: false },
    returnNull: false,
    initAsync: false,
  });
  return instance;
}

function baseLanguage(tag: string): string {
  return tag.toLowerCase().split(/[-_]/)[0] ?? '';
}
