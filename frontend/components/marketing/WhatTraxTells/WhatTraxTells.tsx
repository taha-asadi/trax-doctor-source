import styles from './WhatTraxTells.module.css';

interface Card {
  eyebrow: string;
  title: string;
  body: string;
  accent: 'cyan' | 'violet' | 'mint' | 'amber';
}

const CARDS: Card[] = [
  {
    eyebrow: 'THE BIG THING',
    title: 'The one thing holding your track back',
    body: 'A single-sentence verdict naming the biggest issue between you and a release. Specific to your session — actual bars, actual tracks, actual diagnosis.',
    accent: 'cyan',
  },
  {
    eyebrow: 'THE PRESCRIPTION',
    title: '3 changes that get you closer to pro',
    body: 'A doctor’s order: the quick win you can land in 10 minutes, the honest take you might not want to hear, and the prescribed actions ranked by impact.',
    accent: 'violet',
  },
  {
    eyebrow: 'THE AUDIT',
    title: 'The technical audit when you want depth',
    body: 'Genre comparison, dimension scores, mix and master reports, the full doctor’s prescription with WHY/HOW/BEFORE→AFTER. One click away from the verdict.',
    accent: 'mint',
  },
  {
    eyebrow: 'THE CONVERSATION',
    title: 'Ask anything, get real answers',
    body: 'Chat with TRAX about your track. It knows your bars, your tracks, your chord progression. Plain English, mentor voice. No filler, no generic advice.',
    accent: 'amber',
  },
];

/**
 * Phase 5.3 — "What TRAX tells you" 2x2 grid. Four cards matching the
 * four primary surfaces of the product (verdict + prescription + audit
 * + chat). Same visual language as the dashboard: glass cards with
 * accent eyebrow + display-font headline + body copy.
 */
export function WhatTraxTells() {
  return (
    <section className={styles.section} aria-labelledby="what-tells-title">
      <header className={styles.head}>
        <div className={styles.headEyebrow}>WHAT TRAX TELLS YOU</div>
        <h2 id="what-tells-title" className={styles.headTitle}>
          Four surfaces. One opinion.
        </h2>
      </header>

      <div className={styles.grid}>
        {CARDS.map((c) => (
          <article
            key={c.title}
            className={`${styles.card} ${styles[`accent_${c.accent}`]}`}
          >
            <div className={styles.cardEyebrow}>{c.eyebrow}</div>
            <h3 className={styles.cardTitle}>{c.title}</h3>
            <p className={styles.cardBody}>{c.body}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
