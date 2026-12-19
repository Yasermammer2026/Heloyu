import { detectDirection, FSI, hasArabic, isolate, PDI, splitScriptRuns } from '../script';

describe('hasArabic', () => {
  test.each([
    ['مرحبا', true],
    ['Lina', false],
    ['', false],
    ['123 !?', false],
    ['ﷺ', true], // presentation forms
    ['שלום', false], // Hebrew is RTL but not Arabic script
  ])('%p → %p', (text, expected) => expect(hasArabic(text)).toBe(expected));
});

describe('splitScriptRuns', () => {
  test('single-script text is one run', () => {
    expect(splitScriptRuns('Show more.')).toEqual([{ script: 'latin', text: 'Show more.' }]);
    expect(splitScriptRuns('كيف كان يومك؟')).toEqual([{ script: 'arabic', text: 'كيف كان يومك؟' }]);
  });

  test('mixed text alternates runs and keeps every character', () => {
    const text = 'Lina wrote: كيف كان يومك؟ — ok';
    const runs = splitScriptRuns(text);
    expect(runs).toEqual([
      { script: 'latin', text: 'Lina wrote: ' },
      { script: 'arabic', text: 'كيف كان يومك؟' }, // the Arabic question mark is Arabic script
      { script: 'latin', text: ' — ok' },
    ]);
    expect(runs.map((r) => r.text).join('')).toBe(text);
  });

  test('digits and spaces between Arabic letters stay in the Arabic run', () => {
    expect(splitScriptRuns('عمري 18 عاماً')).toEqual([{ script: 'arabic', text: 'عمري 18 عاماً' }]);
  });

  test('runs without letters join their neighbour: isolates, numbers, punctuation', () => {
    expect(splitScriptRuns(`${FSI}كيف كان يومك؟${PDI}`)).toEqual([
      { script: 'arabic', text: `${FSI}كيف كان يومك؟${PDI}` },
    ]);
    expect(splitScriptRuns('12 – مرحبا')).toEqual([{ script: 'arabic', text: '12 – مرحبا' }]);
    // Punctuation running into Latin text stays with it.
    expect(splitScriptRuns('مرحبا!! Lina')).toEqual([
      { script: 'arabic', text: 'مرحبا' },
      { script: 'latin', text: '!! Lina' },
    ]);
    expect(splitScriptRuns('— 42 —')).toEqual([{ script: 'latin', text: '— 42 —' }]);
  });

  test('empty text has no runs', () => {
    expect(splitScriptRuns('')).toEqual([]);
  });
});

describe('detectDirection', () => {
  test.each([
    ['كيف كان يومك؟', 'rtl'],
    ['Hello مرحبا', 'ltr'],
    ['مرحبا Hello', 'rtl'],
    ['  123 — مرحبا', 'rtl'], // neutrals before the first strong character are skipped
    ['42 Lina', 'ltr'],
    ['שלום', 'rtl'],
    ['Ñandú', 'ltr'],
  ] as const)('%p → %p', (text, expected) => expect(detectDirection(text)).toBe(expected));

  test('text without a letter uses the fallback', () => {
    expect(detectDirection('123 ?!')).toBe('ltr');
    expect(detectDirection('', 'rtl')).toBe('rtl');
  });
});

test('isolate wraps text in first-strong isolate marks', () => {
  expect(isolate('لينا')).toBe(`${FSI}لينا${PDI}`);
  expect(isolate('')).toBe(`${FSI}${PDI}`);
});
