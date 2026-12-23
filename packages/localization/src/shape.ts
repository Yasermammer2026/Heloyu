/** Plural forms Arabic needs beyond English's `_one` and `_other` (CLDR: zero, one, two, few, many, other). */
export type ArabicPluralExtra = 'zero' | 'two' | 'few' | 'many';

/**
 * The same keys as T, with any string values (translations must cover every key). Wherever English has a
 * plural (`x_other`), a translation may add the extra Arabic forms `x_zero`, `x_two`, `x_few` and `x_many`;
 * the localization tests require Arabic to give all six.
 */
export type Shape<T> = { [K in keyof T]: T[K] extends string ? string : Shape<T[K]> } & {
  [K in keyof T as K extends `${infer Base}_other` ? `${Base}_${ArabicPluralExtra}` : never]?: string;
};
