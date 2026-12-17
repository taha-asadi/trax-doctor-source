'use client';

import type { Cadence } from '@/components/pricing/PricingShell/PricingShell';

import styles from './PricingHero.module.css';

interface PricingHeroProps {
  cadence: Cadence;
  onCadenceChange: (next: Cadence) => void;
}

/**
 * Phase 5.4 — pricing hero. Headline + sub-headline + monthly/annual
 * pill toggle. The toggle state is owned by PricingShell so the tier
 * cards below react to it; the hero just renders the control.
 */
export function PricingHero({ cadence, onCadenceChange }: PricingHeroProps) {
  return (
    <header className={styles.hero}>
      <h1 className={styles.headline}>Pick your tier.</h1>
      <p className={styles.sub}>
        From bedroom demo to signed release. Cancel anytime.
      </p>

      <div
        className={styles.toggle}
        role="radiogroup"
        aria-label="Billing cadence"
      >
        <button
          type="button"
          role="radio"
          aria-checked={cadence === 'monthly'}
          className={`${styles.toggleOption} ${cadence === 'monthly' ? styles.toggleActive : ''}`}
          onClick={() => onCadenceChange('monthly')}
        >
          Monthly
        </button>
        <button
          type="button"
          role="radio"
          aria-checked={cadence === 'annual'}
          className={`${styles.toggleOption} ${cadence === 'annual' ? styles.toggleActive : ''}`}
          onClick={() => onCadenceChange('annual')}
        >
          Annual
          <span className={styles.savePill}>Save 17%</span>
        </button>
      </div>
    </header>
  );
}
