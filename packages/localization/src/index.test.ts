import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ar, en, getDirection, initI18n, isSupportedLanguage, resolveLanguage } from './index.ts';

test('Arabic is right-to-left, English left-to-right', () => {
  assert.equal(getDirection('ar'), 'rtl');
  assert.equal(getDirection('ar-EG'), 'rtl');
  assert.equal(getDirection('en-IE'), 'ltr');
});

test('resolveLanguage picks the first supported preference', () => {
  assert.equal(resolveLanguage(['fr-FR', 'ar-EG', 'en']), 'ar');
  assert.equal(resolveLanguage(['de-DE']), 'en');
});

test('Arabic resources cover every English key', () => {
  const keys = (o: object, p = ''): string[] =>
    Object.entries(o).flatMap(([k, v]) => (typeof v === 'string' ? [p + k] : keys(v as object, `${p}${k}.`)));
  assert.deepEqual(keys(ar).sort(), keys(en).sort());
});

test('initI18n is ready synchronously and switches language', async () => {
  const { createInstance } = await import('i18next');
  const i18n = initI18n(createInstance(), 'ar');
  assert.equal(i18n.t('apiStatus.ok'), 'الخادم: يعمل');
  await i18n.changeLanguage('en');
  assert.equal(i18n.t('apiStatus.ok'), 'API: ok');
});

test('language tags: case, underscores, empty and unsupported values', () => {
  assert.equal(resolveLanguage(['AR_eg']), 'ar');
  assert.equal(resolveLanguage(['', 'xx']), 'en');
  assert.equal(resolveLanguage([]), 'en');
  assert.equal(getDirection(''), 'ltr');
  assert.equal(isSupportedLanguage('ar'), true);
  assert.equal(isSupportedLanguage('ar-EG'), false); // routes and storage use base codes only
  assert.equal(isSupportedLanguage('fr'), false);
});

test('Arabic strings keep the same {{placeholders}} as English, and none are empty', () => {
  const flat = (o: object, p = ''): [string, string][] =>
    Object.entries(o).flatMap(([k, v]) =>
      typeof v === 'string' ? [[p + k, v] as [string, string]] : flat(v as object, `${p}${k}.`),
    );
  const arabic = new Map(flat(ar));
  const placeholders = (s: string) => (s.match(/{{\s*\w+\s*}}/g) ?? []).sort();
  for (const [key, english] of flat(en)) {
    const translated = arabic.get(key) ?? '';
    assert.ok(translated.trim().length > 0, `${key} is empty in Arabic`);
    assert.deepEqual(placeholders(translated), placeholders(english), key);
  }
});
