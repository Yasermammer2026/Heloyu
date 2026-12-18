import 'server-only';

import { initI18n, type Language } from '@heloyu/localization';
import { createInstance } from 'i18next';

/** A per-request translator; server components only, so no i18n code ships to the browser. */
export function getTranslator(language: Language) {
  return initI18n(createInstance(), language).getFixedT(language);
}
