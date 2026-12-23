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

const PLURAL = /_(zero|one|two|few|many|other)$/;
const EXTRA = /_(zero|two|few|many)$/;
const ARABIC_FORMS = ['zero', 'one', 'two', 'few', 'many', 'other'];

test('Arabic resources cover every English key, plus only the extra Arabic plural forms', () => {
  const keys = (o: object, p = ''): string[] =>
    Object.entries(o).flatMap(([k, v]) => (typeof v === 'string' ? [p + k] : keys(v as object, `${p}${k}.`)));
  const english = new Set(keys(en));
  const arabic = keys(ar);
  for (const key of english) assert.ok(arabic.includes(key), `${key} is missing in Arabic`);
  for (const key of arabic.filter((k) => !english.has(k))) {
    assert.ok(EXTRA.test(key) && english.has(key.replace(EXTRA, '_other')), `${key} is not an English key`);
  }
  // Every English plural is given all six Arabic forms: a missing "two" would fall back to "other".
  for (const key of english) {
    if (!key.endsWith('_other')) continue;
    const base = key.slice(0, -'_other'.length);
    for (const form of ARABIC_FORMS)
      assert.ok(arabic.includes(`${base}_${form}`), `${base}_${form} is missing in Arabic`);
  }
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
  const english = new Map(flat(en));
  const placeholders = (s: string): string[] => [...(s.match(/{{\s*\w+\s*}}/g) ?? [])].sort();
  for (const [key, translated] of flat(ar)) {
    assert.ok(translated.trim().length > 0, `${key} is empty in Arabic`);
    if (PLURAL.test(key)) {
      // A plural form may leave out {{count}} where Arabic says the number in words (واحد، شخصان),
      // but never adds a placeholder English doesn't have.
      const source = english.get(key.replace(PLURAL, '_other')) ?? '';
      const allowed = placeholders(source);
      for (const p of placeholders(translated)) assert.ok(allowed.includes(p), `${key} adds ${p}`);
      const rest = (list: string[]) => list.filter((p) => !/{{\s*count\s*}}/.test(p));
      assert.deepEqual(rest(placeholders(translated)), rest(allowed), key);
    } else {
      assert.deepEqual(placeholders(translated), placeholders(english.get(key) ?? ''), key);
    }
  }
});

test('Arabic picks its own plural forms; English its two', async () => {
  const { createInstance } = await import('i18next');
  const i18n = initI18n(createInstance(), 'ar');
  const t = (count: number) => i18n.t('people.room.members', { count });
  assert.equal(t(1), 'شخص واحد');
  assert.equal(t(2), 'شخصان');
  assert.match(t(3), /^3 أشخاص$/);
  assert.match(t(11), /^11 شخصًا$/);
  await i18n.changeLanguage('en');
  assert.equal(t(1), '1 person');
  assert.equal(t(2), '2 people');
});

// CIR-09 (requirements v1.2 §7.2): Spark's topics and go-deeper questions will be shared with the whole
// room, so no text may promise that Spark is seen only by you. "Matching never reads chats" stays.
test('no English or Arabic Spark text says that only you see it', () => {
  const entries = (o: object, p = ''): [string, string][] =>
    Object.entries(o).flatMap(([k, v]) =>
      typeof v === 'string' ? [[p + k, v] as [string, string]] : entries(v as object, `${p}${k}.`),
    );
  const onlyYou = /only you|you alone|just you|أنت فقط|وحدك|لك فقط/i;
  for (const [language, resources] of [
    ['en', en],
    ['ar', ar],
  ] as const) {
    const all = entries(resources);
    const spark = all.filter(([key, value]) => /spark/i.test(key) || /spark|سبارك/i.test(value));
    assert.ok(spark.length > 0, `${language}: no Spark text found`);
    for (const [key, value] of spark) assert.doesNotMatch(value, onlyYou, `${language} ${key}: "${value}"`);
  }
  const settings = (resources: object) =>
    entries(resources).filter(([key]) => key.endsWith('settings.spark.body'));
  assert.deepEqual(
    settings(en).map(([, value]) => value),
    ['Optional AI help'],
  );
  assert.deepEqual(
    settings(ar).map(([, value]) => value),
    ['مساعدة اختيارية بالذكاء الاصطناعي'],
  );
  const promises = entries(en).filter(([key]) => key.endsWith('sparkBody'));
  assert.ok(promises.length > 0);
  for (const [, value] of promises) assert.match(value, /Matching never reads chats/);
});
