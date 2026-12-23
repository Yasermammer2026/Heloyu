import type { Fact, Named, Onboarding } from '@heloyu/api-client';
import { personTones, type PersonTone } from '@heloyu/design-tokens';
import type { TFunction } from 'i18next';

/** A person's own colour, the same everywhere for the same person (never lilac: that is AI only). */
export function toneFor(userId: string): PersonTone {
  let hash = 0;
  for (const char of userId) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  return personTones[hash % personTones.length] ?? 'partner';
}

/** First-strong isolation, so a name or hello in another script never reorders the sentence. */
export function isolated(text: string): string {
  return `\u2068${text}\u2069`;
}

export function nameOf(person: { display_name: string | null }, fallback: string): string {
  return person.display_name?.trim() || fallback;
}

/** Up to three shared facts in words; a language fact only when nothing else is shared. */
export function factLines(facts: Fact[], t: TFunction, interests: Named[] | undefined): string[] {
  const value = (fact: Fact): string => {
    if (!fact.value) return '';
    if (fact.kind === 'interest')
      return interests?.find((item) => item.code === fact.value)?.name ?? fact.value;
    if (fact.kind === 'mode') return t(`onboarding.rhythm.modes.${fact.value}`).toLowerCase();
    if (fact.kind === 'time') return t(`onboarding.rhythm.times.${fact.value}`).toLowerCase();
    return fact.value;
  };
  const shared = facts.filter((fact) => ['interest', 'time', 'mode'].includes(fact.kind));
  const chosen = (shared.length ? shared : facts).slice(0, 3);
  return chosen
    .map((fact) => t(`people.introduction.fact.${fact.kind}`, { value: value(fact), defaultValue: '' }))
    .filter(Boolean);
}

/** The language I practise and the one I speak, as their native names (for "help each other"). */
export function myLanguages(
  onboarding: Onboarding | undefined,
): { learning: string; speaking: string } | null {
  const target = onboarding?.languages.targets.find((entry) => entry.active);
  const spoken = onboarding?.languages.spoken[0];
  if (!target || !spoken) return null;
  return { learning: target.language.native_name, speaking: spoken.native_name };
}

/** Hours left in words; never an invented time. */
export function timeLeft(expiresAt: string, now: number, t: TFunction): string | null {
  const ms = Date.parse(expiresAt) - now;
  if (!Number.isFinite(ms) || ms <= 0) return null;
  const hours = Math.floor(ms / 3_600_000);
  return hours >= 1
    ? t('people.introduction.timeLeft_hours', { count: hours })
    : t('people.introduction.timeLeft_minutes');
}
