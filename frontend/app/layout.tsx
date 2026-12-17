import type { Metadata, Viewport } from 'next';

import { AnalyticsProvider } from '@/components/providers/AnalyticsProvider';
import { AuthProvider } from '@/components/providers/AuthProvider';
import { QueryProvider } from '@/components/providers/QueryProvider';

import { fontDisplay, fontMono, fontUi } from './fonts';
import './globals.css';

export const metadata: Metadata = {
  title: 'TRAX Doctor — Know exactly what is wrong with your track',
  description:
    'An AI co-producer for electronic music. Upload your Ableton project or audio file and get a six-dimension health score, genre comparison, and a prescription roadmap in under thirty seconds.',
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL ?? 'http://localhost:3000'),
  openGraph: {
    title: 'TRAX Doctor',
    description:
      'An AI co-producer for electronic music. Six-dimension health score plus a prescription roadmap.',
    type: 'website',
  },
};

export const viewport: Viewport = {
  themeColor: '#000000',
  colorScheme: 'dark',
};

// Runs synchronously in <head> before paint. Reads the intro flag and
// toggles `html.intro-skipped`, which globals.css uses to hide the
// IntroSequence overlay and skip the page reveal animation on repeat
// visits. Wrapped in try/catch so private-mode/disabled-storage browsers
// fall through to the full intro instead of blocking page render.
const introSkipScript = `try{if(localStorage.getItem('qs-intro-seen-v1')==='1')document.documentElement.classList.add('intro-skipped');}catch(e){}`;

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html
      lang="en"
      className={`${fontDisplay.variable} ${fontMono.variable} ${fontUi.variable}`}
      // The pre-paint <script> below mutates <html>.classList to set
      // `intro-skipped` before React hydrates. This is the documented
      // pattern; suppression scopes only to this element's attributes,
      // not subtree hydration warnings.
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: introSkipScript }} />
      </head>
      <body>
        <QueryProvider>
          <AuthProvider>
            <AnalyticsProvider>{children}</AnalyticsProvider>
          </AuthProvider>
        </QueryProvider>
      </body>
    </html>
  );
}
