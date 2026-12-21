import type { Shape } from './shape.ts';

/**
 * UI refinement 2026-12: the signed-in home. It summarises what the person already told us and promises
 * nothing that isn't built: introductions arrive in a later phase, and no notification is implied.
 */
export const homeEn = {
  settings: 'Profile and settings',
  greeting: 'Hello, {{name}}.',
  greetingNoName: 'Hello, you.',
  lead: 'Here’s where things stand.',
  learning: 'You’re practising',
  introductions: {
    title: 'Introductions open soon',
    body: 'We’re preparing the first conversations. There’s nothing you need to do yet.',
    paused: 'Matching is paused. You can turn it back on in settings.',
  },
  campus: {
    member: 'Campus · {{university}}',
    memberDetail: 'University e-mail confirmed',
  },
  profile: {
    title: 'Profile and settings',
    lines: 'Lines filled in: {{filled}} of {{total}}',
  },
};

export const homeAr: Shape<typeof homeEn> = {
  settings: 'الملف الشخصي والإعدادات',
  greeting: 'مرحبًا يا {{name}}.',
  greetingNoName: 'مرحبًا، أنت.',
  lead: 'إليك ملخّص ما لديك.',
  learning: 'تتدرّب على',
  introductions: {
    title: 'التعارف يبدأ قريبًا',
    body: 'نحضّر أولى المحادثات. لا شيء مطلوب منك الآن.',
    paused: 'التطابق متوقف مؤقتًا. يمكنك إعادة تشغيله من الإعدادات.',
  },
  campus: {
    member: 'الحرم الجامعي · {{university}}',
    memberDetail: 'تم تأكيد البريد الجامعي',
  },
  profile: {
    title: 'الملف الشخصي والإعدادات',
    lines: 'الأسطر المكتملة: {{filled}} من {{total}}',
  },
};
