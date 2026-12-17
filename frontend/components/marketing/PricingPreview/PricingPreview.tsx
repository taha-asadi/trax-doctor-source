import Link from 'next/link';

import styles from './PricingPreview.module.css';

interface Tier {
  name: string;
  price: string;
  cadence: string;
  description: string;
  bullets: string[];
  cta: string;
  popular?: boolean;
}

const TIERS: Tier[] = [
  {
    name: 'Free',
    price: '$0',
    cadence: '/month',
    description: 'Try the verdict on one track.',
    bullets: [
      '1 analysis per month',
      '5 chat messages per analysis',
      'THE BIG THING verdict',
      'Cancel anytime',
    ],
    cta: 'Start free',
  },
  {
    name: 'Pro',
    price: '$19',
    cadence: '/month',
    description: 'For producers chasing the label sound.',
    bullets: [
      '20 analyses per month',
      '30 chat messages per analysis',
      'Tell Me More — full top 3 verdicts',
      'Complete technical audit',
    ],
    cta: 'Go Pro',
    popular: true,
  },
];

/**
 * Phase 5.4.1 — pricing preview on the marketing landing. Two tier
 * cards (Free + Pro) at the new $19 Pro price, plus a smaller Studio
 * teaser callout to the side that routes to /pricing (where the
 * Studio waitlist CTA lives).
 *
 * Studio was removed as a purchasable tier — the adapter feature
 * isn't built yet, so a $59 card on the landing risked promising
 * something we couldn't deliver at launch. Producers see Studio as
 * "coming soon" with a clear lead-capture path, not as a purchase.
 */
export function PricingPreview() {
  return (
    <section className={styles.section} aria-labelledby="pricing-preview-title">
      <header className={styles.head}>
        <div className={styles.headEyebrow}>PRICING</div>
        <h2 id="pricing-preview-title" className={styles.headTitle}>
          Pick your tier.
        </h2>
        <p className={styles.headSub}>
          From bedroom demo to signed release. Cancel anytime.
        </p>
      </header>

      <div className={styles.row}>
        {TIERS.map((t) => (
          <article
            key={t.name}
            className={`${styles.card} ${t.popular ? styles.popular : ''}`}
          >
            {t.popular ? (
              <div className={styles.popularBadge}>MOST POPULAR</div>
            ) : null}
            <div className={styles.cardName}>{t.name}</div>
            <div className={styles.priceRow}>
              <span className={styles.price}>{t.price}</span>
              <span className={styles.cadence}>{t.cadence}</span>
            </div>
            <p className={styles.cardDescription}>{t.description}</p>
            <ul className={styles.bullets}>
              {t.bullets.map((b) => (
                <li key={b} className={styles.bullet}>
                  {b}
                </li>
              ))}
            </ul>
            <Link
              href="/pricing"
              className={`${styles.cta} ${t.popular ? styles.ctaPopular : ''}`}
            >
              {t.cta}
            </Link>
          </article>
        ))}

        {/* Studio teaser — informational, not a purchase. Routes to
            /pricing where the full Studio waitlist CTA lives. */}
        <Link href="/pricing#studio" className={styles.studioCallout}>
          <div className={styles.studioEyebrow}>COMING SOON</div>
          <div className={styles.studioName}>TRAX Studio</div>
          <p className={styles.studioBody}>
            The AI co-producer that doesn&apos;t just analyze — it produces.
            Drop in your ideas, get a near-finished Ableton session back.
          </p>
          <div className={styles.studioCta}>
            Join the waitlist
            <span aria-hidden="true">→</span>
          </div>
        </Link>
      </div>
    </section>
  );
}
