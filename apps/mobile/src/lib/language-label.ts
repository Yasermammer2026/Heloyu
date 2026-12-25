import type { TFunction } from 'i18next';
export function languageLabel(language: { code: string; name: string }, t: TFunction) {
  return t(`people.names.${language.code}`, { defaultValue: language.name });
}
export function levelLabel(level: string | null, t: TFunction) {
  return !level || level === 'unknown'
    ? t('people.levels.unknown')
    : level === 'beginner'
      ? t('people.levels.beginner')
      : level.toUpperCase();
}
