import type { AppLanguage } from '@heloyu/api-client';
import { useTranslation } from 'react-i18next';

/** The UI language as the API names it. */
export function useAppLanguage(): AppLanguage {
  const { i18n } = useTranslation();
  return i18n.language === 'ar' ? 'ar' : 'en';
}
