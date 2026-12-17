import styles from './AnalysisHeader.module.css';

interface AnalysisHeaderProps {
  trackName: string;
  fileType: string;
  bpm: number | null;
  musicalKey: string | null;
  durationSeconds: number | null;
  detectedGenre: string | null;
  overallScore: number | null;
  analysisSource: 'als' | 'audio' | null;
  /** Streaming-in-progress flag — drives the ANALYZING / ANALYSIS
   *  COMPLETE badge. When pending=true, the badge pulses cyan. */
  pending?: boolean;
  /** When false, hide the stats row (BPM/Key/Duration/Genre) and the
   *  score chip entirely instead of showing gray skeleton bars. Used
   *  by the live dashboard while the stats event hasn't fired yet —
   *  empty placeholder space confused producers. Static dashboard
   *  callers leave this undefined (defaults to true). */
  showStats?: boolean;
}

function formatDuration(seconds: number | null): string {
  if (seconds == null) return '—';
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${String(s).padStart(2, '0')}`;
}

function formatGenre(genre: string | null): string {
  if (!genre) return '—';
  return genre.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

/** Compact header for the analysis dashboard. Track name + file-type
 *  badge + BPM + key + duration + detected genre + overall score chip.
 *
 *  Pending mode (during SSE streaming): unknown fields show shimmer
 *  skeletons, eyebrow flips to "ANALYZING" + pulsing cyan dot. Mounts
 *  immediately on /analyses/[id] when status='processing'. */
export function AnalysisHeader({
  trackName,
  fileType,
  bpm,
  musicalKey,
  durationSeconds,
  detectedGenre,
  overallScore,
  analysisSource,
  pending = false,
  showStats = true,
}: AnalysisHeaderProps) {
  return (
    <header className={styles.header}>
      <div className={styles.left}>
        <div className={styles.eyebrowRow}>
          {pending ? (
            <span className={`${styles.eyebrow} ${styles.eyebrowPending}`}>
              <span className={styles.pendingDot} aria-hidden="true" />
              ANALYZING
            </span>
          ) : (
            <span className={styles.eyebrow}>ANALYSIS COMPLETE</span>
          )}
          <span className={styles.fileTypeBadge}>{fileType.toUpperCase()}</span>
          {analysisSource === 'audio' ? (
            <span className={styles.audioBadge}>AUDIO PIPELINE</span>
          ) : null}
        </div>
        <h1 className={styles.title}>{trackName}</h1>
        {showStats ? (
          <dl className={styles.stats}>
            <Stat
              label="BPM"
              value={bpm != null ? String(Math.round(bpm)) : null}
            />
            <Stat label="Key" value={musicalKey} />
            <Stat
              label="Duration"
              value={durationSeconds != null ? formatDuration(durationSeconds) : null}
            />
            <Stat
              label="Genre"
              value={detectedGenre ? formatGenre(detectedGenre) : null}
            />
          </dl>
        ) : null}
      </div>
      {showStats ? <ScoreChip score={overallScore} /> : null}
    </header>
  );
}

function Stat({
  label,
  value,
}: {
  label: string;
  value: string | null;
}) {
  return (
    <div className={styles.stat}>
      <dt>{label}</dt>
      <dd>{value ?? '—'}</dd>
    </div>
  );
}

function ScoreChip({ score }: { score: number | null }) {
  if (score == null) return null;
  return (
    <div className={styles.scoreChip}>
      <div className={styles.scoreLabel}>OVERALL</div>
      <div className={styles.scoreValue}>{score}</div>
      <div className={styles.scoreMax}>/100</div>
    </div>
  );
}
