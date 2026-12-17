'use client';

import { useMemo } from 'react';

import styles from './ProcessingWaveform.module.css';

interface ProcessingWaveformProps {
  /** Number of bars. Default 64 — wide enough to feel like a waveform,
   *  cheap enough to animate. */
  bars?: number;
  /** Deterministic seed for the per-bar phases so SSR matches client. */
  seed?: number;
}

/** Decorative audio-reactive bar bank for the processing page. All
 *  animation lives in CSS — no JS frame loop. The per-bar phase + base
 *  height is derived deterministically from the seed so the SSR HTML
 *  matches the first client render (no hydration mismatch). */
export function ProcessingWaveform({ bars = 64, seed = 21 }: ProcessingWaveformProps) {
  const bands = useMemo(() => {
    // Mulberry32 — same PRNG as Starfield for consistent fingerprint.
    let s = seed >>> 0;
    const rand = () => {
      s |= 0;
      s = (s + 0x6d2b79f5) | 0;
      let t = Math.imul(s ^ (s >>> 15), 1 | s);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };

    return Array.from({ length: bars }, (_, i) => ({
      key: i,
      // Base height 20% to 95%
      height: 20 + rand() * 75,
      // Animation delay — staggered so the wave looks alive.
      delay: rand() * 1.2,
      duration: 0.8 + rand() * 0.6,
    }));
  }, [bars, seed]);

  return (
    <div className={styles.wrap} aria-hidden="true">
      {bands.map((b) => (
        <span
          key={b.key}
          className={styles.bar}
          style={{
            height: `${b.height}%`,
            animationDelay: `${b.delay}s`,
            animationDuration: `${b.duration}s`,
          }}
        />
      ))}
    </div>
  );
}
