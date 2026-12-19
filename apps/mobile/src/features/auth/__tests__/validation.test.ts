import {
  ageOn,
  asciiDigits,
  birthdayProblem,
  codeProblem,
  emailProblem,
  isoDate,
  passwordProblem,
} from '../validation';

const today = new Date('2026-12-19T12:00:00Z');

test('email: required, obvious typos, and valid addresses', () => {
  expect(emailProblem('')).toBe('required');
  expect(emailProblem('   ')).toBe('required');
  expect(emailProblem('ada@')).toBe('email');
  expect(emailProblem('ada example.com')).toBe('email');
  expect(emailProblem(' ada@example.com ')).toBeNull();
});

test('password: required and at least 10 characters (the API rule)', () => {
  expect(passwordProblem('')).toBe('required');
  expect(passwordProblem('123456789')).toBe('password_short');
  expect(passwordProblem('1234567890')).toBeNull();
  expect(passwordProblem('كلمة مرور طويلة')).toBeNull();
});

test('codes are exactly six digits', () => {
  expect(codeProblem('123456')).toBeNull();
  expect(codeProblem(' 123456 ')).toBeNull();
  expect(codeProblem('12345')).toBe('code_format');
  expect(codeProblem('12345a')).toBe('code_format');
  expect(codeProblem('1234567')).toBe('code_format');
});

test('Arabic-Indic and Persian digits are accepted', () => {
  expect(asciiDigits('١٩٩٠')).toBe('1990');
  expect(asciiDigits('۱۲۳')).toBe('123');
  expect(isoDate({ day: '٠٥', month: '٠٣', year: '١٩٩٠' })).toBe('1990-03-05');
});

test('dates must exist on the calendar', () => {
  expect(isoDate({ day: '29', month: '2', year: '2000' })).toBe('2000-02-29');
  expect(isoDate({ day: '29', month: '2', year: '2001' })).toBeNull();
  expect(isoDate({ day: '31', month: '4', year: '1990' })).toBeNull();
  expect(isoDate({ day: '1', month: '13', year: '1990' })).toBeNull();
  expect(isoDate({ day: '1', month: '1', year: '90' })).toBeNull();
  expect(isoDate({ day: 'a', month: '1', year: '1990' })).toBeNull();
});

test('age counts whole years, birthdays included', () => {
  expect(ageOn('2008-12-19', today)).toBe(18);
  expect(ageOn('2008-12-20', today)).toBe(17);
  expect(ageOn('2008-11-30', today)).toBe(18);
});

test('birthday problems mirror the API: empty, invalid, future, implausible, under 18', () => {
  expect(birthdayProblem({ day: '', month: '', year: '' }, today)).toBe('required');
  expect(birthdayProblem({ day: '31', month: '2', year: '1990' }, today)).toBe('date_invalid');
  expect(birthdayProblem({ day: '1', month: '1', year: '2027' }, today)).toBe('date_in_future');
  expect(birthdayProblem({ day: '1', month: '1', year: '1900' }, today)).toBe('date_implausible');
  expect(birthdayProblem({ day: '20', month: '12', year: '2008' }, today)).toBe('under_minimum_age');
  expect(birthdayProblem({ day: '19', month: '12', year: '2008' }, today)).toBeNull();
});
