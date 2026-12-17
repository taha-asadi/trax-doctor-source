'use client';

import { motion, useScroll, useTransform, useReducedMotion } from 'framer-motion';
import Link from 'next/link';
import { useRef } from 'react';

import { QuantusphereLogo } from '@/components/brand/QuantusphereLogo/QuantusphereLogo';

import styles from './HeroCinematic.module.css';

const EASE_OUT = [0.16, 1, 0.3, 1] as const;

export function HeroCinematic() {
  const ref = useRef<HTMLElement>(null);
  const reduced = useReducedMotion();
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ['start start', 'end start'],
  });

  const orbY = useTransform(scrollYProgress, [0, 1], ['0%', '24%']);
  const orbScale = useTransform(scrollYProgress, [0, 1], [1, 1.08]);
  const orbOpacity = useTransform(scrollYProgress, [0, 0.9], [1, 0.15]);
  const contentY = useTransform(scrollYProgress, [0, 1], ['0%', '-12%']);
  const contentOpacity = useTransform(scrollYProgress, [0, 0.8], [1, 0]);

  return (
    <section ref={ref} className={styles.hero} aria-labelledby="hero-headline">
      <motion.div
        className={styles.orb}
        style={reduced ? undefined : { y: orbY, scale: orbScale, opacity: orbOpacity }}
        aria-hidden="true"
      >
        <div className={styles.orbHalo} />
        <div className={styles.orbInner}>
          <QuantusphereLogo size={620} glow="strong" spinning />
        </div>
      </motion.div>

      <motion.div
        className={styles.content}
        style={reduced ? undefined : { y: contentY, opacity: contentOpacity }}
      >
        <motion.div
          className={styles.eyebrow}
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.9, ease: EASE_OUT, delay: 3.0 }}
        >
          <span className={styles.eyebrowDot} />
          Quantasphere · TRAX
        </motion.div>

        <h1 id="hero-headline" className={styles.headline}>
          <motion.span
            className={styles.headlineWord}
            initial={{ opacity: 0, y: 32 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 1.1, ease: EASE_OUT, delay: 3.15 }}
          >
            Your AI
          </motion.span>{' '}
          <motion.span
            className={`${styles.headlineWord} ${styles.headlineAccent}`}
            initial={{ opacity: 0, y: 32 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 1.1, ease: EASE_OUT, delay: 3.32 }}
          >
            co-producer.
          </motion.span>
        </h1>

        <motion.p
          className={styles.sub}
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 1.0, ease: EASE_OUT, delay: 3.6 }}
        >
          Upload your track. Get the honest take your DAW can&apos;t give you —
          what&apos;s working, what&apos;s pulling it down, and what to fix first.
        </motion.p>

        <motion.div
          className={styles.ctaRow}
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.9, ease: EASE_OUT, delay: 3.85 }}
        >
          <Link href="/upload" className={styles.primaryCta}>
            <span>Upload your track</span>
            <span className={styles.ctaArrow} aria-hidden="true">→</span>
          </Link>
          <a href="#in-action" className={styles.secondaryCta}>
            See it in action
          </a>
        </motion.div>
      </motion.div>

      <motion.div
        className={styles.scrollCue}
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 1.2, ease: EASE_OUT, delay: 4.2 }}
        aria-hidden="true"
      >
        <span className={styles.scrollLabel}>Scroll</span>
        <span className={styles.scrollLine} />
      </motion.div>
    </section>
  );
}
