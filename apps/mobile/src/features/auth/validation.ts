/** Client-side checks mirror the API's (which stay authoritative) so people see problems early. */
export const PASSWORD_MIN = 10;
export const MINIMUM_AGE = 18;

// Deliberately simple: the API validates fully; this only catches obvious typos.
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export type FieldProblem =
  | 'required'
  | 'email'
  | 'password_short'
  | 'date_invalid'
  | 'date_in_future'
  | 'date_implausible'
  | 'under_minimum_age'
  | 'code_format'
  | 'terms_required';

export function emailProblem(value: string): FieldProblem | null {
  const email = value.trim();
  if (!email) return 'required';
  return EMAIL.test(email) ? null : 'email';
}

export function passwordProblem(value: string): FieldProblem | null {
  if (!value) return 'required';
  return value.length < PASSWORD_MIN ? 'password_short' : null;
}

export function codeProblem(value: string): FieldProblem | null {
  return /^\d{6}$/.test(value.trim()) ? null : 'code_format';
}

export interface DateParts {
  day: string;
  month: string;
  year: string;
}

/** Converts digits in any script (e.g. Arabic-Indic ٠١٢) to ASCII, so Arabic keyboards work. */
export function asciiDigits(value: string): string {
  return value.replace(/[\u0660-\u0669\u06F0-\u06F9]/g, (digit) => String((digit.charCodeAt(0) & 0xf) % 10));
}

/** YYYY-MM-DD for a real calendar date, or null. */
export function isoDate({ day, month, year }: DateParts): string | null {
  const d = Number(asciiDigits(day.trim()));
  const m = Number(asciiDigits(month.trim()));
  const y = Number(asciiDigits(year.trim()));
  if (!Number.isInteger(d) || !Number.isInteger(m) || !Number.isInteger(y) || y < 1000 || y > 9999) {
    return null;
  }
  const date = new Date(Date.UTC(y, m - 1, d));
  if (date.getUTCFullYear() !== y || date.getUTCMonth() !== m - 1 || date.getUTCDate() !== d) return null;
  return date.toISOString().slice(0, 10);
}

/** Whole years between the date of birth and today (UTC), as the API counts them. */
export function ageOn(birth: string, today: Date): number {
  const [y, m, d] = birth.split('-').map(Number) as [number, number, number];
  const ty = today.getUTCFullYear();
  const beforeBirthday =
    today.getUTCMonth() + 1 < m || (today.getUTCMonth() + 1 === m && today.getUTCDate() < d);
  return ty - y - (beforeBirthday ? 1 : 0);
}

export function birthdayProblem(parts: DateParts, today = new Date()): FieldProblem | null {
  if (!parts.day.trim() && !parts.month.trim() && !parts.year.trim()) return 'required';
  const iso = isoDate(parts);
  if (!iso) return 'date_invalid';
  if (iso > today.toISOString().slice(0, 10)) return 'date_in_future';
  const age = ageOn(iso, today);
  if (age > 120) return 'date_implausible';
  return age < MINIMUM_AGE ? 'under_minimum_age' : null;
}
