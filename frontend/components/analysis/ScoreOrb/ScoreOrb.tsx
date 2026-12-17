import styles from './ScoreOrb.module.css';

export interface ScoreOrbProps {
  score: number;
  maxScore?: number;
  genre?: string;
  /** Italic descriptor under the score, e.g. "strong with refinements". */
  verdict?: string;
  size?: number;
  /** If false, rings hold still. Default true. */
  rotating?: boolean;
}

/**
 * The signature multi-ring score orb. Three concentric circles rotate at
 * different speeds in alternating directions (40s / 55s reverse / 70s),
 * each in a different brand color. Score sits in the center.
 *
 * Visual reference: docs/handoff/mockups/quantusphere-landing.html
 * lines 925-973 (CSS) and 2257-2280 (markup).
 */
export function ScoreOrb({
  score,
  maxScore = 100,
  genre,
  verdict,
  size = 280,
  rotating = true,
}: ScoreOrbProps) {
  return (
    <div
      className={`${styles.orb} ${rotating ? styles.rotating : ''}`}
      style={{ width: size, height: size }}
    >
      <svg viewBox="0 0 280 280" className={styles.svg}>
        <circle className={styles.bgRing} cx="140" cy="140" r="120" />
        <circle className={styles.bgRing} cx="140" cy="140" r="100" />
        <circle className={styles.bgRing} cx="140" cy="140" r="80" />

        <circle
          className={`${styles.fillRing} ${styles.outer}`}
          cx="140"
          cy="140"
          r="120"
          stroke="#00F0FF"
          strokeDasharray="600 1000"
        />
        <circle
          className={`${styles.fillRing} ${styles.middle}`}
          cx="140"
          cy="140"
          r="100"
          stroke="#9D4EDD"
          strokeDasharray="380 1000"
          opacity="0.6"
        />
        <circle
          className={`${styles.fillRing} ${styles.inner}`}
          cx="140"
          cy="140"
          r="80"
          stroke="#FF006E"
          strokeDasharray="220 1000"
          opacity="0.4"
        />
      </svg>
      <div className={styles.content}>
        {genre ? <div className={styles.genre}>{genre}</div> : null}
        <div className={styles.score}>{score}</div>
        <div className={styles.max}>/{maxScore}</div>
        {verdict ? <div className={styles.verdict}>{verdict}</div> : null}
      </div>
    </div>
  );
}
