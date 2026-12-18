import { cssVariables } from '@heloyu/design-tokens';
import { getDirection, isSupportedLanguage, supportedLanguages } from '@heloyu/localization';
import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import type { CSSProperties } from 'react';

export const metadata: Metadata = {
  title: 'heloyu admin',
  robots: { index: false, follow: false },
};

export function generateStaticParams() {
  return supportedLanguages.map((lang) => ({ lang }));
}

const tokenStyle = {
  ...cssVariables(),
  margin: 0,
  minHeight: '100vh',
  background: 'var(--hy-color-background)',
  color: 'var(--hy-color-text)',
  fontFamily: 'var(--hy-font-family)',
} as CSSProperties;

export default async function RootLayout({ children, params }: LayoutProps<'/[lang]'>) {
  const { lang } = await params;
  if (!isSupportedLanguage(lang)) notFound();

  return (
    <html lang={lang} dir={getDirection(lang)}>
      <body style={tokenStyle}>{children}</body>
    </html>
  );
}
