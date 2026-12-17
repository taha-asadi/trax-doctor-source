import styles from './WhatTraxIsNot.module.css';

interface NotCard {
  not: string;
  reason: string;
}

const CARDS: NotCard[] = [
  {
    not: 'Not a track generator like Suno',
    reason:
      'Your track stays yours. TRAX is the producer next to you in the studio, not the producer replacing you.',
  },
  {
    not: 'Not music theory homework',
    reason:
      'Plain English only. No percentile bands, no academic jargon. Mentor voice — like a respected pro who actually wants to help.',
  },
  {
    not: 'Not generic AI',
    reason:
      'Trained on real electronic music data — 19 genres, label catalogues, signature analysis. The diagnosis is specific to your session, not a stock template.',
  },
];

/**
 * Phase 5.3 — "What TRAX is NOT" three-card horizontal section.
 * Positioning by negative space: the three loudest misconceptions
 * about AI music tools, named and dismissed up front.
 */
export function WhatTraxIsNot() {
  return (
    <section className={styles.section} aria-labelledby="what-not-title">
      <header className={styles.head}>
        <div className={styles.headEyebrow}>WHAT TRAX IS NOT</div>
        <h2 id="what-not-title" className={styles.headTitle}>
          Clear about what we&apos;re not building.
        </h2>
      </header>

      <div className={styles.row}>
        {CARDS.map((c) => (
          <article key={c.not} className={styles.card}>
            <div className={styles.cardCross} aria-hidden="true">
              ✕
            </div>
            <h3 className={styles.cardNot}>{c.not}</h3>
            <p className={styles.cardReason}>{c.reason}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
