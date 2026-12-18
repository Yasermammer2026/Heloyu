/** Foundation strings only. Product copy arrives with each feature. */
export const en = {
  common: {
    appName: 'heloyu',
    tagline: 'Show more. Say less.',
    apiStatus: {
      checking: 'API: checking…',
      ok: 'API: ok',
      unreachable: 'API: unreachable',
    },
    layoutDirection: 'Layout: {{direction}}',
    switchLanguage: 'عربي',
  },
} as const;

type Shape<T> = { [K in keyof T]: T[K] extends string ? string : Shape<T[K]> };

export const ar: Shape<typeof en> = {
  common: {
    appName: 'heloyu',
    tagline: 'أظهِر أكثر. قُل أقل.',
    apiStatus: {
      checking: 'الخادم: جارٍ الفحص…',
      ok: 'الخادم: يعمل',
      unreachable: 'الخادم: غير متاح',
    },
    layoutDirection: 'الاتجاه: {{direction}}',
    switchLanguage: 'English',
  },
};
