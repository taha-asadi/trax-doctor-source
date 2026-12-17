import { Inter, Fraunces, JetBrains_Mono } from 'next/font/google';


export const fontDisplay = Fraunces({
  subsets: ['latin'],
  weight: ['300', '400', '500'],
  style: ['normal', 'italic'],
  variable: '--font-display',
  display: 'swap',
});

export const fontMono = JetBrains_Mono({
  subsets: ['latin'],
  weight: ['300', '400', '500'],
  variable: '--font-mono',
  display: 'swap',
});

export const fontUi = Inter({subsets: ['latin'], variable: '--font-ui', display:'swap'});
