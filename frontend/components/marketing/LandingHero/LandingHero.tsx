import Link from 'next/link';

import styles from './LandingHero.module.css';

/**
 * Phase 5.3 hero — TRAX repositioning hero. Two-line headline in
 * display serif, body-scale sub-headline, primary upload CTA, optional
 * demo link, and a proof element below.
 *
 * Visual style: left-aligned within a centered container, generous
 * vertical whitespace, dust particle background bleeds through from
 * the Starfield mounted at the page level.
 */
export function LandingHero() {
  return (
    <section className={styles.hero} aria-labelledby="landing-hero-headline">
      <div className={styles.preHeadline}>FROM BEDROOM DEMO TO SIGNED RELEASE</div>

      <h1 id="landing-hero-headline" className={styles.headline}>
        <span className={styles.headlineLine}>Your ideas are good.</span>
        <span className={styles.headlineLine}>Now make them sound pro.</span>
      </h1>

      <p className={styles.subHeadline}>
        Upload your Ableton project. TRAX shows you exactly what&apos;s missing
        between your demo and a signed release. Plain English, not music theory.
      </p>

      <div className={styles.ctaRow}>
        <Link href="/upload" className={styles.primaryCta}>
          Upload your track free
        </Link>
        {/* Secondary CTA — placeholder link for now. Wires up to the
            actual demo video reel in a later phase. */}
        <a href="#demo" className={styles.secondaryCta}>
          or watch the 60-second demo
        </a>
      </div>

      <p className={styles.proof}>
        25 years of pro production knowledge from the world&apos;s top electronic
        labels, encoded into one tool. Built by pros, for producers chasing the
        pro label sound.
      </p>
    </section>
  );
}
