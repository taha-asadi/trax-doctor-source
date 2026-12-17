'use client';

import { motion, useInView, useReducedMotion } from 'framer-motion';
import { useRef } from 'react';

import styles from './WhatTraxDoes.module.css';

const EASE = [0.22, 1, 0.36, 1] as const;

interface Feature {
  title: string;
  body: string;
  accent: 'cyan' | 'violet' | 'mint' | 'pink';
  icon: React.ReactNode;
}

const FEATURES: Feature[] = [
  {
    title: 'Six dimensions, scored honestly.',
    body:
      'Mix, master, arrangement, sound design, harmony, and rhythm — measured against the standard of a signed release, not the average upload.',
    accent: 'cyan',
    icon: (
      <svg viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="16" cy="16" r="13" />
        <circle cx="16" cy="16" r="8" />
        <circle cx="16" cy="16" r="3" fill="currentColor" />
      </svg>
    ),
  },
  {
    title: 'Compared to the actual standard.',
    body:
      'Your track measured against the harmonic, dynamic, and spectral fingerprints of top-charting references in your exact genre.',
    accent: 'violet',
    icon: (
      <svg viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M4 22 L10 14 L14 18 L20 10 L28 18" />
        <circle cx="10" cy="14" r="1.4" fill="currentColor" />
        <circle cx="20" cy="10" r="1.4" fill="currentColor" />
      </svg>
    ),
  },
  {
    title: 'Ask anything, in plain English.',
    body:
      'Chat with TRAX about your actual track. It knows your BPM, your key, your mix balance, your reference comparisons — and answers from that, not from generic advice.',
    accent: 'mint',
    icon: (
      <svg viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M6 8 h20 a2 2 0 0 1 2 2 v10 a2 2 0 0 1 -2 2 h-14 l-6 5 v-19 a2 2 0 0 1 2 -2 z" />
        <circle cx="12" cy="15" r="1" fill="currentColor" />
        <circle cx="16" cy="15" r="1" fill="currentColor" />
        <circle cx="20" cy="15" r="1" fill="currentColor" />
      </svg>
    ),
  },
  {
    title: 'A prescription you can act on tonight.',
    body:
      'Specific moves — boost here, carve there, retime that — ranked by impact. No vague "improve your mix" advice. Things you can do before the kettle finishes boiling.',
    accent: 'pink',
    icon: (
      <svg viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M8 4 h12 a2 2 0 0 1 2 2 v22 a2 2 0 0 1 -2 2 h-12 a2 2 0 0 1 -2 -2 v-22 a2 2 0 0 1 2 -2 z" />
        <path d="M11 12 h10 M11 17 h10 M11 22 h6" />
      </svg>
    ),
  },
];

export function WhatTraxDoes() {
  const ref = useRef<HTMLElement>(null);
  const reduced = useReducedMotion();
  const inView = useInView(ref, { once: true, margin: '-15% 0px -15% 0px' });

  return (
    <section ref={ref} id="what-it-hears" className={styles.section} aria-labelledby="what-trax-does-headline">
      <motion.div
        className={styles.intro}
        initial={{ opacity: 0, y: 24 }}
        animate={inView || reduced ? { opacity: 1, y: 0 } : {}}
        transition={{ duration: 0.9, ease: EASE }}
      >
        <span className={styles.eyebrow}>WHAT TRAX DOES</span>
        <h2 id="what-trax-does-headline" className={styles.headline}>
          A producer&apos;s tools.{' '}
          <span className={styles.headlineAccent}>An engineer&apos;s ear.</span>
        </h2>
      </motion.div>

      <div className={styles.grid}>
        {FEATURES.map((feat, i) => (
          <motion.article
            key={feat.title}
            className={`${styles.card} ${styles[`accent_${feat.accent}`]}`}
            initial={{ opacity: 0, y: 40 }}
            animate={inView || reduced ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.85, ease: EASE, delay: 0.1 + i * 0.12 }}
          >
            <div className={styles.iconWrap}>
              <div className={styles.iconHalo} />
              <div className={styles.iconInner}>{feat.icon}</div>
            </div>
            <h3 className={styles.cardTitle}>{feat.title}</h3>
            <p className={styles.cardBody}>{feat.body}</p>
          </motion.article>
        ))}
      </div>
    </section>
  );
}
