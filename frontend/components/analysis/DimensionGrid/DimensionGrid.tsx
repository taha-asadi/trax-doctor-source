import { DimensionCard } from '@/components/analysis/DimensionCard/DimensionCard';
import { DIMENSION_KEYS, DIMENSION_LABELS, type ProjectScores } from '@/lib/api/types';

import styles from './DimensionGrid.module.css';

interface DimensionGridProps {
  scores: ProjectScores | null;
  /** When true and scores is null, render skeleton cards instead of
   *  bailing. Used by /analyses/[id] during live streaming. */
  pending?: boolean;
}

/**
 * Per-dimension accent rotation. Fixed mapping so producers learn to
 * associate "the violet card" with harmony, "the amber card" with
 * complexity, etc.
 *
 * Column layout (3×2 desktop) — chosen so no column repeats a hue:
 *   col 1: arrangement (cyan)   / completion (mint)
 *   col 2: harmony     (violet) / complexity (amber)
 *   col 3: groove      (mint)   / mix        (pink)
 * Mint appears twice but only diagonally (never in the same column or
 * row).
 */
const ACCENT_BY_DIMENSION = {
  arrangement: 'cyan',
  harmony: 'violet',
  groove: 'mint',
  completion: 'mint',
  complexity: 'amber',
  mix: 'pink',
} as const;

/**
 * 3×2 grid (desktop) / 2×3 (tablet) / 1×6 (mobile) of dimension cards.
 * Modes:
 *   - scores present  → real cards
 *   - scores null, pending → skeleton cards (live streaming)
 *   - scores null, !pending → render nothing (audio path)
 */
export function DimensionGrid({ scores, pending = false }: DimensionGridProps) {
  if (!scores) {
    if (!pending) return null;
    return (
      <div className={styles.grid}>
        {DIMENSION_KEYS.map((dim) => (
          <SkeletonCard
            key={dim}
            label={DIMENSION_LABELS[dim]}
            accent={ACCENT_BY_DIMENSION[dim]}
          />
        ))}
      </div>
    );
  }

  return (
    <div className={styles.grid}>
      {DIMENSION_KEYS.map((dim) => (
        <DimensionCard
          key={dim}
          dimension={dim}
          score={scores[dim]}
          complexityState={dim === 'complexity' ? scores.complexity_state : null}
          accentColor={ACCENT_BY_DIMENSION[dim]}
        />
      ))}
    </div>
  );
}

interface SkeletonCardProps {
  label: string;
  accent: 'cyan' | 'violet' | 'mint' | 'amber' | 'pink';
}

function SkeletonCard({ label, accent }: SkeletonCardProps) {
  return (
    <article className={`${styles.skel} ${styles[`accent_${accent}`]}`}>
      <div className={styles.skelHead}>
        <span className={`qs-skeleton ${styles.skelIcon}`} aria-hidden="true" />
        <span className={styles.skelLabel}>{label}</span>
      </div>
      <span
        className="qs-skeleton"
        style={{ width: 90, height: 44 }}
        aria-hidden="true"
      />
      <span
        className="qs-skeleton"
        style={{ height: 4, width: '100%', borderRadius: 999 }}
        aria-hidden="true"
      />
    </article>
  );
}
