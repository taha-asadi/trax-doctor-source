import type { ReactNode } from 'react';

import {
  DIMENSION_LABELS,
  type DimensionKey,
  type ProjectScores,
} from '@/lib/api/types';

import styles from './DimensionCard.module.css';

export interface DimensionCardProps {
  dimension: DimensionKey;
  /** 0-100 score for this dimension. */
  score: number;
  /**
   * For the complexity card only: backend ships a separate
   * `complexity_state` indicating whether the project sits below/at/above
   * its genre's track-count norm. Color-neutral per Phase 4A decision:
   * the state is contextual, not good/bad.
   */
  complexityState?: ProjectScores['complexity_state'] | null;
  /** Accent color used for the bar fill + the score number. */
  accentColor: 'cyan' | 'violet' | 'pink' | 'mint' | 'amber';
}

/**
 * Per-dimension one-sentence descriptions for the hover tooltip. Short
 * and grounded in what the scorer actually measures — these surface in
 * the browser's native title affordance for accessibility. Phase 7
 * polish can swap to a styled tooltip if needed.
 */
const DIMENSION_DESCRIPTIONS: Record<DimensionKey, string> = {
  arrangement:
    'Section count, durations, and transitions vs. the genre arrangement norm.',
  harmony:
    'Chord variety, key stability, and modal coherence vs. the genre signature.',
  groove:
    'Bass syncopation, kick density, swing feel, and rhythmic pocket vs. genre norms.',
  completion:
    'How production-ready the project is: process discipline, master limiter, mixing depth.',
  complexity:
    'Track count and layer density vs. the genre norm. Higher is not always better.',
  mix: 'EQ/compressor coverage, gain staging hygiene, and busing structure.',
};

const COMPLEXITY_STATE_LABELS: Record<NonNullable<ProjectScores['complexity_state']>, string> = {
  below: 'BELOW NORM',
  at: 'AT NORM',
  above: 'ABOVE NORM',
};

/**
 * SVG icons per dimension. Six distinct glyphs so producers can scan
 * the grid by shape, not just by label. All 24px stroke-only — they
 * inherit the accent color via currentColor.
 */
const DIMENSION_ICONS: Record<DimensionKey, ReactNode> = {
  arrangement: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <rect x="3" y="3" width="18" height="18" rx="2" />
      <path d="M3 9h18M9 3v18" />
    </svg>
  ),
  harmony: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M9 18V5l12-2v13" />
      <circle cx="6" cy="18" r="3" />
      <circle cx="18" cy="16" r="3" />
    </svg>
  ),
  groove: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M3 12h2l2-8 4 16 4-12 2 4h4" />
    </svg>
  ),
  completion: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <polyline points="20 6 9 17 4 12" />
    </svg>
  ),
  complexity: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <circle cx="12" cy="12" r="3" />
      <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4" />
    </svg>
  ),
  mix: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6" />
    </svg>
  ),
};

export function DimensionCard({
  dimension,
  score,
  complexityState,
  accentColor,
}: DimensionCardProps) {
  const label = DIMENSION_LABELS[dimension];
  const description = DIMENSION_DESCRIPTIONS[dimension];
  const rounded = Math.round(score);
  const pct = Math.max(0, Math.min(100, score));

  // Color-neutral complexity state classes — ABOVE = cyan, AT =
  // gray/white, BELOW = violet. None of these read as "good" or "bad".
  const stateClass =
    complexityState === 'above'
      ? styles.stateAbove
      : complexityState === 'below'
        ? styles.stateBelow
        : styles.stateAt;

  return (
    <article
      className={`${styles.card} ${styles[`accent_${accentColor}`]}`}
      // Native tooltip — accessible by default. Phase 7 polish can
      // swap to a styled tooltip if producers ask for richer text.
      title={description}
    >
      <div className={styles.head}>
        <div className={styles.icon} aria-hidden="true">
          {DIMENSION_ICONS[dimension]}
        </div>
        <div className={styles.label}>{label}</div>
      </div>

      <div className={styles.score}>
        <span className={styles.value}>{rounded}</span>
        <span className={styles.max}>/100</span>
      </div>

      <div className={styles.bar}>
        <div className={styles.barFill} style={{ width: `${pct}%` }} />
      </div>

      {/* Complexity card only: state badge under the bar. */}
      {dimension === 'complexity' && complexityState ? (
        <div className={`${styles.stateBadge} ${stateClass}`}>
          {COMPLEXITY_STATE_LABELS[complexityState]}
        </div>
      ) : null}

      {/* Reserved slot for the producer-language summary that Phase 4B
          will surface once the backend ships scores.<dimension>.summary.
          Empty in Phase 4A — kept here so layout doesn't shift later. */}
      <div className={styles.summarySlot} aria-hidden="true" />
    </article>
  );
}
