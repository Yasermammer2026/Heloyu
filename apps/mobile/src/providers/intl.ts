/**
 * Plural rules for every language the app speaks. Hermes has no full Intl.PluralRules, and without it
 * i18next only knows "one" and "other": Arabic would say «3 شخص» instead of «3 أشخاص». The polyfill is
 * plain JavaScript (no native code) and installs itself only where the engine lacks the API.
 * Import this before i18n starts.
 */
import '@formatjs/intl-pluralrules/polyfill.js';
import '@formatjs/intl-pluralrules/locale-data/ar.js';
import '@formatjs/intl-pluralrules/locale-data/en.js';
