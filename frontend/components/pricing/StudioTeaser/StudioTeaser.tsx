'use client';

import styles from './StudioTeaser.module.css';

interface StudioTeaserProps {
  onJoinWaitlist: () => void;
}

/**
 * Phase 5.4.1 — informational + lead-capture teaser for Studio.
 * Studio adapter isn't built yet, so it can't be a purchasable tier
 * without misleading producers. This section lives below the Free /
 * Pro cards and above the feature comparison; visually
 * differentiated (violet-tinted gradient border) so it doesn't
 * compete with the Pro card's cyan-violet glow above.
 *
 * The "Join Studio waitlist" CTA opens the existing
 * StudioWaitlistModal (managed by PricingShell), which writes to the
 * waitlist table the "Adapt to a template" button already uses.
 * source="studio_teaser_pricing" stamps where the signup came from.
 */
export function StudioTeaser({ onJoinWaitlist }: StudioTeaserProps) {
  return (
    <section
      id="studio"
      className={styles.section}
      aria-labelledby="studio-teaser-title"
    >
      <div className={styles.eyebrow}>COMING SOON</div>
      <h2 id="studio-teaser-title" className={styles.headline}>
        TRAX Studio
      </h2>
      <p className={styles.sub}>
        The AI co-producer that doesn&apos;t just analyze — it produces. Drop
        in your ideas, pick a Tasadi template, get a near-finished Ableton
        session back.
      </p>

      <ul className={styles.bullets}>
        <li>Adapt your composition into a curated trance template</li>
        <li>Built on 25 years of pro production methodology</li>
        <li>Output ready to refine and ship from Ableton</li>
        <li>Early access for first 100 producers on the waitlist</li>
      </ul>

      <button
        type="button"
        className={styles.cta}
        onClick={onJoinWaitlist}
      >
        Join the Studio waitlist
        <span aria-hidden="true">→</span>
      </button>
    </section>
  );
}
