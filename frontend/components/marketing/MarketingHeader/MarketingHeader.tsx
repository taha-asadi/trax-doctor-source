'use client';

import { useState } from 'react';

import { IntroSequence } from '@/components/brand/IntroSequence/IntroSequence';
import { MarketingNav } from '@/components/marketing/MarketingNav/MarketingNav';
import type { MarketingNavProps } from '@/components/marketing/MarketingNav/MarketingNav';

interface MarketingHeaderProps {
  /** Forwarded to MarketingNav. */
  nav?: Omit<MarketingNavProps, 'logoReady'>;
  /** If true (default) the intro plays on first visit. */
  showIntro?: boolean;
}

/**
 * Coordinates the IntroSequence with MarketingNav. Owns the `navLogoReady`
 * state so that once the intro logo has flown to the nav, the nav's
 * placeholder logo mark fades in to take over.
 */
export function MarketingHeader({ nav, showIntro = true }: MarketingHeaderProps) {
  const [navLogoReady, setNavLogoReady] = useState(!showIntro);

  return (
    <>
      {showIntro ? <IntroSequence onComplete={() => setNavLogoReady(true)} /> : null}
      <MarketingNav {...nav} logoReady={navLogoReady} />
    </>
  );
}
