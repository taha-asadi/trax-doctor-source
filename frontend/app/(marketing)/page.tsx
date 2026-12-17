import { Starfield } from '@/components/brand/Starfield/Starfield';
import { ClosingCta } from '@/components/landing/ClosingCta/ClosingCta';
import { HeroCinematic } from '@/components/landing/HeroCinematic/HeroCinematic';
import { HowItWorks } from '@/components/landing/HowItWorks/HowItWorks';
import { ProductInAction } from '@/components/landing/ProductInAction/ProductInAction';
import { WhatTraxDoes } from '@/components/landing/WhatTraxDoes/WhatTraxDoes';
import { LandingFooter } from '@/components/marketing/LandingFooter/LandingFooter';
import { MarketingHeader } from '@/components/marketing/MarketingHeader/MarketingHeader';

import styles from './page.module.css';

export default function LandingPage() {
  return (
    <>
      <Starfield />
      <MarketingHeader
        nav={{
          links: [
            { href: '#how-it-works', label: 'How it works' },
            { href: '#what-it-hears', label: 'What it hears' },
          ],
          signInHref: '/signin',
          cta: { href: '/upload', label: 'Upload' },
        }}
      />
      <main className={styles.page} data-page-reveal>
        <HeroCinematic />
        <div className={styles.container}>
          <ProductInAction />
          <WhatTraxDoes />
          <HowItWorks />
        </div>
        <ClosingCta />
      </main>
      <LandingFooter />
    </>
  );
}
