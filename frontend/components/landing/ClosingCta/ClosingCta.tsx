'use client';

import { motion, useInView, useReducedMotion } from 'framer-motion';
import Link from 'next/link';
import { useRef } from 'react';

import { QuantusphereLogo } from '@/components/brand/QuantusphereLogo/QuantusphereLogo';

import styles from './ClosingCta.module.css';

const EASE = [0.22, 1, 0.36, 1] as const;

export function ClosingCta() {
  const ref = useRef<HTMLElement>(null);
  const reduced = useReducedMotion();
  const inView = useInView(ref, { once: true, margin: '-20% 0px -20% 0px' });

  return (
    <section ref={ref} className={styles.section} aria-labelledby="closing-cta-headline">
      <div className={styles.orbBackdrop} aria-hidden="true">
        <div className={styles.orbHalo} />
        <div className={styles.orbInner}>
          <QuantusphereLogo size={420} glow="strong" spinning />
        </div>
      </div>

      <motion.div
        className={styles.content}
        initial={{ opacity: 0, y: 36 }}
        animate={inView || reduced ? { opacity: 1, y: 0 } : {}}
        transition={{ duration: 1.0, ease: EASE }}
      >
        <span className={styles.eyebrow}>READY WHEN YOU ARE</span>
        <h2 id="closing-cta-headline" className={styles.headline}>
          Hear what TRAX hears in{' '}
          <span className={styles.headlineAccent}>your track.</span>
        </h2>
        <p className={styles.sub}>
          Drop a project, get the verdict, and ship a release that sounds the
          way you always meant it to.
        </p>
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={inView || reduced ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 0.9, ease: EASE, delay: 0.25 }}
        >
          <Link href="/upload" className={styles.cta}>
            <span>Upload your track</span>
            <span className={styles.ctaArrow} aria-hidden="true">→</span>
          </Link>
        </motion.div>
      </motion.div>
    </section>
  );
}
