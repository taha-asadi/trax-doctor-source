'use client';

import { motion, useInView, useReducedMotion } from 'framer-motion';
import { useRef } from 'react';

import styles from './HowItWorks.module.css';

const EASE = [0.22, 1, 0.36, 1] as const;

interface Step {
  number: string;
  eyebrow: string;
  title: string;
  body: string;
  icon: React.ReactNode;
}

const STEPS: Step[] = [
  {
    number: '01',
    eyebrow: 'UPLOAD',
    title: 'Drop your project.',
    body:
      'Ableton .als or audio — wav, mp3, flac. TRAX accepts what you have. No format conversion, no stem-splitting prep.',
    icon: (
      <svg viewBox="0 0 40 40" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M20 24 V8" />
        <path d="M14 14 L20 8 L26 14" />
        <path d="M8 28 V32 A2 2 0 0 0 10 34 H30 A2 2 0 0 0 32 32 V28" />
      </svg>
    ),
  },
  {
    number: '02',
    eyebrow: 'ANALYZE',
    title: 'TRAX listens.',
    body:
      'Six dimensions, harmonic comparison, mix + master diagnostics, reference matching — all streaming in real time. Takes about a minute.',
    icon: (
      <svg viewBox="0 0 40 40" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M6 20 V20 M10 16 V24 M14 12 V28 M18 18 V22 M22 14 V26 M26 10 V30 M30 16 V24 M34 20 V20" />
      </svg>
    ),
  },
  {
    number: '03',
    eyebrow: 'PRESCRIPTION',
    title: 'Get the moves.',
    body:
      'A verdict you can act on, ranked roadmap of fixes, and a chat that knows your track. Open it in your DAW and start cutting.',
    icon: (
      <svg viewBox="0 0 40 40" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 6 H28 A2 2 0 0 1 30 8 V34 A2 2 0 0 1 28 36 H12 A2 2 0 0 1 10 34 V8 A2 2 0 0 1 12 6 Z" />
        <path d="M14 13 H26 M14 19 H26 M14 25 H22" />
        <circle cx="32" cy="11" r="3.5" fill="currentColor" />
      </svg>
    ),
  },
];

export function HowItWorks() {
  const ref = useRef<HTMLElement>(null);
  const reduced = useReducedMotion();
  const inView = useInView(ref, { once: true, margin: '-15% 0px -15% 0px' });

  return (
    <section ref={ref} id="how-it-works" className={styles.section} aria-labelledby="how-it-works-headline">
      <motion.div
        className={styles.intro}
        initial={{ opacity: 0, y: 24 }}
        animate={inView || reduced ? { opacity: 1, y: 0 } : {}}
        transition={{ duration: 0.9, ease: EASE }}
      >
        <span className={styles.eyebrow}>HOW IT WORKS</span>
        <h2 id="how-it-works-headline" className={styles.headline}>
          Three steps. About a minute.
        </h2>
      </motion.div>

      <div className={styles.steps}>
        <div className={styles.connector} aria-hidden="true">
          <motion.div
            className={styles.connectorFill}
            initial={{ scaleX: 0 }}
            animate={inView || reduced ? { scaleX: 1 } : {}}
            transition={{ duration: 1.6, ease: EASE, delay: 0.3 }}
          />
        </div>

        {STEPS.map((step, i) => (
          <motion.article
            key={step.number}
            className={styles.step}
            initial={{ opacity: 0, y: 40 }}
            animate={inView || reduced ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.9, ease: EASE, delay: 0.2 + i * 0.2 }}
          >
            <div className={styles.numberWrap}>
              <span className={styles.number}>{step.number}</span>
              <div className={styles.iconBadge}>{step.icon}</div>
            </div>
            <span className={styles.stepEyebrow}>{step.eyebrow}</span>
            <h3 className={styles.stepTitle}>{step.title}</h3>
            <p className={styles.stepBody}>{step.body}</p>
          </motion.article>
        ))}
      </div>
    </section>
  );
}
