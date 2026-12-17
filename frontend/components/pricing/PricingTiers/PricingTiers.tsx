'use client';

import Link from 'next/link';

import type { Cadence } from '@/components/pricing/PricingShell/PricingShell';

import styles from './PricingTiers.module.css';

interface PricingTiersProps {
  cadence: Cadence;
  onProClick: () => void;
}

interface Tier {
  name: string;
  description: string;
  monthlyPrice: number;
  annualPrice: number;
  bullets: string[];
  cta: { label: string };
  popular?: boolean;
}

// Phase 5.4.2 — Free bullets tightened to 1 / 5 / verdict only; no
// audit preview. Pro bullets unchanged but the "full session
// context" line is now meaningful (free chat dropped to basic
// context). Together they create a real upgrade story instead of a
// marginal one.
const TIERS: Tier[] = [
  {
    name: 'Free',
    description: 'Try the verdict on one track.',
    monthlyPrice: 0,
    annualPrice: 0,
    bullets: [
      '1 analysis per month',
      '5 chat messages per analysis',
      'THE BIG THING verdict',
      'Cancel anytime',
    ],
    cta: { label: 'Start free' },
  },
  {
    name: 'Pro',
    description: 'For producers chasing the label sound.',
    monthlyPrice: 19,
    annualPrice: 190,
    bullets: [
      '20 analyses per month',
      '30 chat messages per analysis',
      'Tell Me More — top 3 issues',
      'Complete technical audit',
      'Chat with full session context',
      'Cancel anytime',
    ],
    cta: { label: 'Go Pro' },
    popular: true,
  },
];

/**
 * Phase 5.4.1 — two pricing tier cards (Free + Pro). Pro carries a
 * "MOST POPULAR" badge + filled gradient CTA + slight elevation.
 * Free links to /signup directly; Pro opens a stub modal until
 * Stripe lands in Phase 6.
 *
 * Studio was removed as a purchasable tier — the adapter feature
 * isn't built yet so charging $59 for "more quota + a promise" was
 * a weak value prop. Studio reappears below the cards as an
 * informational teaser (StudioTeaser component) collecting waitlist
 * emails. Tier infrastructure for 'studio' stays intact in the DB
 * + TIER_LIMITS for QA promotion and eventual launch.
 */
export function PricingTiers({
  cadence,
  onProClick,
}: PricingTiersProps) {
  return (
    <section className={styles.section} aria-label="Pricing tiers">
      <div className={styles.row}>
        {TIERS.map((t) => (
          <TierCard
            key={t.name}
            tier={t}
            cadence={cadence}
            onProClick={onProClick}
          />
        ))}
      </div>
    </section>
  );
}

interface TierCardProps {
  tier: Tier;
  cadence: Cadence;
  onProClick: () => void;
}

function TierCard({ tier, cadence, onProClick }: TierCardProps) {
  const price =
    cadence === 'annual' ? tier.annualPrice : tier.monthlyPrice;
  const priceLabel = price === 0 ? '$0' : `$${price}`;
  const cadenceLabel = cadence === 'annual' ? '/year' : '/month';

  // Annual savings tag — only renders on paid tiers when annual is
  // active. Computed as (12 * monthlyPrice - annualPrice) so the
  // copy reflects the actual saving (not a hardcoded 17%).
  const yearlySaving =
    tier.monthlyPrice > 0 && cadence === 'annual'
      ? tier.monthlyPrice * 12 - tier.annualPrice
      : 0;

  return (
    <article
      className={`${styles.card} ${tier.popular ? styles.popular : ''}`}
    >
      {tier.popular ? (
        <div className={styles.popularBadge}>MOST POPULAR</div>
      ) : null}

      <div className={styles.cardName}>{tier.name}</div>

      <div className={styles.priceRow}>
        <span className={styles.price}>{priceLabel}</span>
        <span className={styles.cadenceLabel}>{cadenceLabel}</span>
      </div>

      {yearlySaving > 0 ? (
        <div className={styles.savingNote}>
          Saves ${yearlySaving} vs monthly
        </div>
      ) : null}

      <p className={styles.cardDescription}>{tier.description}</p>

      <ul className={styles.bullets}>
        {tier.bullets.map((b) => (
          <li key={b} className={styles.bullet}>
            {b}
          </li>
        ))}
      </ul>

      <CtaButton tier={tier} onProClick={onProClick} />
    </article>
  );
}

function CtaButton({
  tier,
  onProClick,
}: {
  tier: Tier;
  onProClick: () => void;
}) {
  const classes = `${styles.cta} ${tier.popular ? styles.ctaPopular : ''}`;

  // Free: direct link to signup.
  if (tier.name === 'Free') {
    return (
      <Link href="/signup?tier=free" className={classes}>
        {tier.cta.label}
      </Link>
    );
  }

  // Pro: stub modal until Stripe lands in Phase 6.
  return (
    <button type="button" className={classes} onClick={onProClick}>
      {tier.cta.label}
    </button>
  );
}
