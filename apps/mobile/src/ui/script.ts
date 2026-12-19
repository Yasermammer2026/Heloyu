/**
 * Script and direction helpers. Heloyu text mixes scripts (an English UI quoting an Arabic message, an
 * Arabic UI showing a Latin name), so fonts and direction follow the text itself, never the UI locale.
 */

const ARABIC = '\u0600-\u06FF\u0750-\u077F\u0870-\u089F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF';
const HEBREW = '\u0590-\u05FF\uFB1D-\uFB4F';
const ARABIC_CHAR = new RegExp(`[${ARABIC}]`);
const RTL_CHAR = new RegExp(`[${ARABIC}${HEBREW}]`);
/** An Arabic run, including spaces, digits and punctuation between Arabic letters. */
const ARABIC_RUN = new RegExp(
  `[${ARABIC}](?:[\\s\\d\\p{P}\\p{S}\\u200c-\\u200f\\u2066-\\u2069]*[${ARABIC}])*`,
  'gu',
);
/** First character with a strong direction: a letter of any script. */
const STRONG_CHAR = /\p{L}/u;

export type Script = 'arabic' | 'latin';
export type ScriptRun = { script: Script; text: string };
export type TextDirection = 'ltr' | 'rtl';

/** Unicode bidi isolates: FIRST STRONG ISOLATE … POP DIRECTIONAL ISOLATE. */
export const FSI = '\u2068';
export const PDI = '\u2069';

export function hasArabic(text: string): boolean {
  return ARABIC_CHAR.test(text);
}

/**
 * Splits text into Arabic and non-Arabic runs so each gets its own font family. Neutral characters
 * (spaces, digits, punctuation) between two Arabic letters stay in the Arabic run; others stay Latin.
 */
export function splitScriptRuns(text: string): ScriptRun[] {
  const raw: ScriptRun[] = [];
  let index = 0;
  for (const match of text.matchAll(ARABIC_RUN)) {
    if (match.index > index) raw.push({ script: 'latin', text: text.slice(index, match.index) });
    raw.push({ script: 'arabic', text: match[0] });
    index = match.index + match[0].length;
  }
  if (index < text.length) raw.push({ script: 'latin', text: text.slice(index) });

  // A run without letters (isolate marks, spaces, digits, punctuation) has no script of its own:
  // it joins its neighbour, so isolated or numbered Arabic text stays one Arabic run.
  const runs: ScriptRun[] = [];
  for (const run of raw) {
    const previous = runs[runs.length - 1];
    if (previous && !STRONG_CHAR.test(run.text)) previous.text += run.text;
    else if (previous && !STRONG_CHAR.test(previous.text))
      runs[runs.length - 1] = { ...run, text: previous.text + run.text };
    else runs.push({ ...run });
  }
  return runs;
}

/** Direction of the first strong character, as the Unicode "first strong" rule does. */
export function detectDirection(text: string, fallback: TextDirection = 'ltr'): TextDirection {
  for (const char of text) {
    if (RTL_CHAR.test(char)) return 'rtl';
    if (STRONG_CHAR.test(char)) return 'ltr';
  }
  return fallback;
}

/**
 * Wraps user-supplied text (names, answers, messages) in a bidi isolate so it cannot reorder the
 * surrounding sentence, e.g. an Arabic name inside an English string or the reverse.
 */
export function isolate(text: string): string {
  return `${FSI}${text}${PDI}`;
}
