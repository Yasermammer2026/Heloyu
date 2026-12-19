/** The same keys as T, with any string values (translations must cover every key). */
export type Shape<T> = { [K in keyof T]: T[K] extends string ? string : Shape<T[K]> };
