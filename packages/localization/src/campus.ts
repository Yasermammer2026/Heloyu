import type { Shape } from './shape.ts';

/**
 * Phase 3.5: Campus Connect, V3 p. 8. A university e-mail is an optional signal that the person studies or
 * works there: never described as identity, trust or safety (SAF-05).
 */
export const campusEn = {
  invited: '{{name}} invited you · optional',
  optional: 'Optional',
  title: 'Your {{name}} email',
  titleGeneric: 'Your uni email',
  label: 'University email',
  placeholder: 'you@your-university.edu',
  recognised: '{{name}}, {{city}}',
  recognisedNoCity: '{{name}}',
  unknown: 'We don’t know this university yet. You can still join without one.',
  send: 'Send code',
  skip: 'Skip — join without a university',
  note: 'We only use this address to send you a code. We don’t keep it.',
  code: {
    title: 'Check your uni email',
    body: 'We sent a 6-digit code to the address below. It works for 10 minutes.',
    label: 'Code',
    confirm: 'Confirm',
    resend: 'Send a new code',
    sent: 'New code sent.',
    otherEmail: 'Use another email',
  },
  done: {
    title: 'University choices are open',
    body: 'Choose Campus for {{name}} or University students for any university. This verifies email access only.',
    continue: 'Continue',
  },
  member: {
    title: 'Your university',
    status: 'Verified until {{date}}',
    expired: 'Expired on {{date}}. Verify again to use Campus and University students.',
    leave: 'Remove my university',
    leaveBody:
      'Campus and University students stop working until you verify again. Your other choices stay as they are.',
    renew: 'Verify again',
  },
  errors: {
    unknown_university: 'We don’t know this university yet.',
    email_in_use: 'This university email is already used by another Heloyu account.',
    invalid_code: 'That code isn’t right.',
    code_expired: 'This code has expired. Ask for a new one.',
    university_unavailable: 'This university isn’t on Heloyu right now.',
    invite_expired: 'This invite link has expired. You can still join.',
    invite_not_found: 'This invite link doesn’t work. You can still join.',
    invalid: 'Enter an email address.',
  },
};

export const campusAr: Shape<typeof campusEn> = {
  invited: 'دعتك {{name}} · اختياري',
  optional: 'اختياري',
  title: 'بريدك في {{name}}',
  titleGeneric: 'بريدك الجامعي',
  label: 'البريد الجامعي',
  placeholder: 'you@your-university.edu',
  recognised: '{{name}}، {{city}}',
  recognisedNoCity: '{{name}}',
  unknown: 'لا نعرف هذه الجامعة بعد. يمكنك الانضمام من دونها.',
  send: 'أرسل الرمز',
  skip: 'تخطَّ — انضم من دون جامعة',
  note: 'نستخدم هذا العنوان فقط لنرسل إليك رمزًا، ولا نحتفظ به.',
  code: {
    title: 'تحقّق من بريدك الجامعي',
    body: 'أرسلنا رمزًا من ٦ أرقام إلى العنوان أدناه. يعمل لمدة ١٠ دقائق.',
    label: 'الرمز',
    confirm: 'تأكيد',
    resend: 'أرسل رمزًا جديدًا',
    sent: 'أُرسل رمز جديد.',
    otherEmail: 'استخدم بريدًا آخر',
  },
  done: {
    title: 'خيارات الجامعة متاحة لك',
    body: 'اختر الجامعة للقاء أشخاص من {{name}} أو طلاب الجامعات لأي جامعة. يثبت ذلك الوصول إلى البريد فقط.',
    continue: 'متابعة',
  },
  member: {
    title: 'جامعتك',
    status: 'موثَّق حتى {{date}}',
    expired: 'انتهى في {{date}}. وثّق مجددًا لاستخدام خياري الجامعة وطلاب الجامعات.',
    leave: 'أزل جامعتي',
    leaveBody: 'يتوقف خيارا الجامعة وطلاب الجامعات حتى توثّق مجددًا، وتبقى اختياراتك الأخرى كما هي.',
    renew: 'وثّق مجددًا',
  },
  errors: {
    unknown_university: 'لا نعرف هذه الجامعة بعد.',
    email_in_use: 'هذا البريد الجامعي مستخدم في حساب آخر على هيلويو.',
    invalid_code: 'هذا الرمز غير صحيح.',
    code_expired: 'انتهت صلاحية هذا الرمز. اطلب رمزًا جديدًا.',
    university_unavailable: 'هذه الجامعة غير متاحة على هيلويو حاليًا.',
    invite_expired: 'انتهت صلاحية رابط الدعوة. يمكنك الانضمام رغم ذلك.',
    invite_not_found: 'رابط الدعوة هذا لا يعمل. يمكنك الانضمام رغم ذلك.',
    invalid: 'أدخل عنوان بريد إلكتروني.',
  },
};
